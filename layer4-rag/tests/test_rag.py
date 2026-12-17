import importlib
import sys
import types
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / "layer4-rag" / "embedding-service"
DOCS = ROOT / "layer4-rag" / "documents"
MODEL = ROOT / ".cache" / "bge-small-en-v1.5"
sys.path.insert(0, str(SERVICE))

import chunking  # noqa: E402
import lexical  # noqa: E402
from hybrid import rrf_fuse  # noqa: E402

REQUIRED_DOCS = {
    "lease_terms_and_conditions", "rent_payment_options_and_late_fees", "maintenance_slas_and_process",
    "community_rules_and_policies", "move_out_checklist_and_deposit", "emergency_maintenance_procedures",
}


def test_all_six_documents_are_chunked():
    chunks = chunking.load_documents(DOCS)
    assert {c.doc_id for c in chunks} == REQUIRED_DOCS
    assert all(len(c.text) <= chunking.MAX_CHARS + 200 for c in chunks)
    assert len({c.id for c in chunks}) == len(chunks)
    assert all(c.text.startswith(c.title) for c in chunks)


def test_chunk_ids_are_stable():
    first = [c.id for c in chunking.load_documents(DOCS)]
    assert first == [c.id for c in chunking.load_documents(DOCS)]


def test_long_sections_are_split():
    body = "\n\n".join(f"### Part {i}\n" + "word " * 120 for i in range(6))
    chunks = chunking.chunk_markdown("doc", f"# Title\n## Big\n{body}")
    assert len(chunks) > 1 and all(len(c.text) <= chunking.MAX_CHARS + 50 for c in chunks)


def test_lexical_tokens_and_vectors():
    assert lexical.tokenize("Bounced checks are charged") == ["bounc", "check", "charg"]
    q = lexical.query_sparse_vector("auto-pay discount")
    d = lexical.document_sparse_vector("Auto-pay gives a 5% discount", avg_len=10)
    assert set(q["indices"]) <= set(d["indices"])
    assert q["indices"] == sorted(q["indices"])


def test_rrf_prefers_items_ranked_well_in_both_lists():
    fused = rrf_fuse([["a", "b", "c"], ["b", "d", "a"]])
    assert [pid for pid, _ in fused][:2] == ["b", "a"]


# ---------------------------------------------------------------- Lambda handler
class FakeEmbedder:
    dimension = 4

    def __init__(self, *_):
        pass

    def embed(self, texts, is_query=False):
        return np.ones((len(texts), 4), dtype=np.float32) / 2


class FakeStore:
    def __init__(self, fail=False):
        self.fail = fail
        self.upserts = []

    def search_both(self, dense, sparse, limit):
        from qdrant_store import VectorStoreUnavailable

        if self.fail:
            raise VectorStoreUnavailable("down")
        p = lambda i, doc: {"id": i, "score": 0.5, "payload": {"doc_id": doc, "title": doc, "section": "S", "text": "t"}}  # noqa: E731
        return [p("1", "lease"), p("2", "rent")], [p("2", "rent"), p("3", "rules")]

    def recreate(self, dim):
        self.recreated = dim

    def upsert(self, points):
        self.upserts.extend(points)

    def health(self):
        return {"points": len(self.upserts)}


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setitem(sys.modules, "embedder", types.SimpleNamespace(Embedder=FakeEmbedder))
    sys.modules.pop("app", None)
    module = importlib.import_module("app")
    module._store = FakeStore()
    yield module
    sys.modules.pop("app", None)


class GatewayContext:
    client_context = types.SimpleNamespace(custom={"bedrockAgentCoreGatewayId": "gw-1", "bedrockAgentCoreToolName": "search-policies___search_policies"})


def test_search_fuses_dense_and_sparse(app):
    result = app.handler({"query": "late fee", "top_k": 2}, GatewayContext())
    assert result["ok"] and [r["document"] for r in result["results"]] == ["rent", "lease"]


def test_gateway_calls_cannot_run_admin_ops(app):
    result = app.handler({"op": "index", "chunks": [{"id": "x"}], "query": "pets"}, GatewayContext())
    assert result["ok"] and "results" in result and app._store.upserts == []


def test_index_op_writes_dense_and_sparse_vectors(app):
    chunk = {"id": "c1", "doc_id": "d", "title": "T", "section": "S", "text": "Pets are allowed with a deposit"}
    result = app.handler({"op": "index", "recreate": True, "chunks": [chunk]})
    assert result["indexed"] == 1
    point = app._store.upserts[0]
    assert set(point["vector"]) == {"dense", "bm25"} and point["vector"]["bm25"]["indices"]


def test_vector_db_down_is_reported_not_raised(app):
    app._store = FakeStore(fail=True)
    result = app.handler({"query": "pets"}, GatewayContext())
    assert result == {"ok": False, "error": "vector_db_unavailable", "message": "Policy search is temporarily unavailable."}


# ---------------------------------------------------------------- real model (optional)
@pytest.mark.skipif(not (MODEL / "onnx" / "model.onnx").exists(), reason="model not downloaded to .cache/")
def test_real_model_hybrid_finds_autopay_policy():
    from embedder import Embedder
    from lexical import Bm25Index

    emb = Embedder(MODEL)
    chunks = chunking.load_documents(DOCS)
    dense = emb.embed([c.text for c in chunks]) @ emb.embed(["discount if rent is pulled from my bank automatically"], is_query=True)[0]
    sparse = Bm25Index([c.text for c in chunks]).scores("discount if rent is pulled from my bank automatically")
    fused = rrf_fuse([list(np.argsort(-dense)[:20]), list(np.argsort(-sparse)[:20])])
    top3 = {chunks[i].doc_id for i, _ in fused[:3]}
    assert "rent_payment_options_and_late_fees" in top3

"""Lambda (container image): self-hosted embeddings + policy search.

Two ways in:
1. AgentCore Gateway tool `search_policies` -> event {"query": ..., "top_k": ...}.
   Embeds the query with the local model and searches Qdrant on EC2.
2. Admin operations from the deployment scripts (direct Lambda invoke only):
   {"op": "health"}, {"op": "embed", "texts": [...], "is_query": bool},
   {"op": "index", "chunks": [...], "recreate": true}.
   Calls that come through the Gateway can only run the search.
"""

from __future__ import annotations

import json
import logging
import os
import time

from embedder import Embedder
from hybrid import CANDIDATES, rrf_fuse
from lexical import document_sparse_vector, query_sparse_vector, tokenize
from qdrant_store import QdrantStore, VectorStoreUnavailable

logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

MODEL_DIR = os.environ.get("MODEL_DIR", os.path.join(os.path.dirname(__file__), "model"))
MODEL_NAME = os.environ.get("MODEL_NAME", "BAAI/bge-small-en-v1.5")

_started = time.perf_counter()
EMBEDDER = Embedder(MODEL_DIR)  # loaded once per execution environment (cold start)
logger.info(json.dumps({"event": "model_loaded", "model": MODEL_NAME, "dimension": EMBEDDER.dimension,
                        "load_ms": round((time.perf_counter() - _started) * 1000)}))

_store: QdrantStore | None = None


def store() -> QdrantStore:
    global _store
    if _store is None:
        _store = QdrantStore(
            url=os.environ["QDRANT_URL"],
            collection=os.environ.get("QDRANT_COLLECTION", "keystone_policies"),
            api_key=os.environ.get("QDRANT_API_KEY"),
        )
    return _store


def _from_gateway(context) -> bool:
    custom = getattr(getattr(context, "client_context", None), "custom", None) or {}
    return "bedrockAgentCoreGatewayId" in custom or "bedrockAgentCoreToolName" in custom


def search_policies(query: str, top_k: int = 3) -> dict:
    query = " ".join(str(query or "").split())[:500]
    if not query:
        return {"ok": False, "error": "missing_query", "message": "A question is required."}
    try:
        top_k = max(1, min(int(top_k or 3), 5))
    except (TypeError, ValueError):
        top_k = 3
    started = time.perf_counter()
    vector = EMBEDDER.embed([query], is_query=True)[0].tolist()
    embed_ms = (time.perf_counter() - started) * 1000
    try:
        dense_hits, sparse_hits = store().search_both(vector, query_sparse_vector(query), CANDIDATES)
    except VectorStoreUnavailable as exc:
        logger.error(json.dumps({"event": "vector_db_unavailable", "error": str(exc)}))
        return {"ok": False, "error": "vector_db_unavailable", "message": "Policy search is temporarily unavailable."}

    points = {h["id"]: h for h in dense_hits + sparse_hits}
    dense_score = {h["id"]: h["score"] for h in dense_hits}
    fused = rrf_fuse([[h["id"] for h in dense_hits], [h["id"] for h in sparse_hits]])[:top_k]
    results = [
        {
            "document": points[pid]["payload"].get("doc_id"),
            "title": points[pid]["payload"].get("title"),
            "section": points[pid]["payload"].get("section"),
            "score": round(float(dense_score.get(pid, 0.0)), 3),
            "rrf": round(score, 4),
            "text": (points[pid]["payload"].get("text") or "")[:1500],
        }
        for pid, score in fused
    ]
    logger.info(json.dumps({
        "event": "policy_search", "query": query, "top_k": top_k, "embed_ms": round(embed_ms, 1),
        "total_ms": round((time.perf_counter() - started) * 1000, 1),
        "results": [(r["document"], r["section"], r["score"]) for r in results],
    }))
    return {"ok": True, "query": query, "results": results}


def _index(event: dict) -> dict:
    chunks = event.get("chunks") or []
    if event.get("recreate"):
        store().recreate(EMBEDDER.dimension)
    vectors = EMBEDDER.embed([c["text"] for c in chunks]) if chunks else []
    avg_len = event.get("avg_tokens") or (sum(len(tokenize(c["text"])) for c in chunks) / max(len(chunks), 1))
    points = [
        {
            "id": c["id"],
            "vector": {"dense": v.tolist(), "bm25": document_sparse_vector(c["text"], avg_len)},
            "payload": {k: c[k] for k in ("doc_id", "title", "section", "text")},
        }
        for c, v in zip(chunks, vectors)
    ]
    for start in range(0, len(points), 64):
        store().upsert(points[start:start + 64])
    return {"ok": True, "indexed": len(points), "dimension": EMBEDDER.dimension, **store().health()}


def handler(event, context=None):
    event = event if isinstance(event, dict) else {}
    op = event.get("op")
    if op and not _from_gateway(context):
        if op == "health":
            try:
                return {"ok": True, "model": MODEL_NAME, "dimension": EMBEDDER.dimension, **store().health()}
            except VectorStoreUnavailable as exc:
                return {"ok": False, "model": MODEL_NAME, "error": "vector_db_unavailable", "message": str(exc)}
        if op == "embed":
            vectors = EMBEDDER.embed(list(event.get("texts") or []), is_query=bool(event.get("is_query")))
            return {"ok": True, "model": MODEL_NAME, "dimension": EMBEDDER.dimension, "vectors": vectors.tolist()}
        if op == "index":
            return _index(event)
        if op == "search":
            return search_policies(event.get("query"), event.get("top_k", 3))
        return {"ok": False, "error": "unknown_op"}
    return search_policies(event.get("query"), event.get("top_k", 3))

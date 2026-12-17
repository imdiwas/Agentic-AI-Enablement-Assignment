"""Layer 4 retrieval test: do differently-worded questions return the right document?

    python layer4-rag/eval_retrieval.py --mode lambda          # deployed embedding Lambda + Qdrant
    python layer4-rag/eval_retrieval.py --mode local --model-dir .cache/bge-small-en-v1.5
                                                               # same model in-process, exact cosine search

Pass rule: one of the top-k passages (k=3, the number the agent receives)
comes from the expected document, or from a document listed in
also_acceptable because it states the same fact. Top-1 accuracy is
reported as well.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "embedding-service"))


def local_searcher(model_dir: str, dense_only: bool):
    """Same chunking, model and fusion as the Lambda, with exact in-memory search."""
    import numpy as np

    from chunking import load_documents
    from embedder import Embedder
    from hybrid import CANDIDATES, rrf_fuse
    from lexical import Bm25Index

    embedder = Embedder(model_dir)
    chunks = load_documents(HERE / "documents")
    matrix = embedder.embed([c.text for c in chunks])
    bm25 = Bm25Index([c.text for c in chunks])

    def search(query: str, k: int):
        dense = matrix @ embedder.embed([query], is_query=True)[0]
        dense_rank = [int(i) for i in np.argsort(-dense)[:CANDIDATES]]
        if dense_only:
            order = dense_rank[:k]
        else:
            sparse = bm25.scores(query)
            sparse_rank = [int(i) for i in np.argsort(-sparse)[:CANDIDATES] if sparse[i] > 0]
            order = [i for i, _ in rrf_fuse([dense_rank, sparse_rank])[:k]]
        return [{"document": chunks[i].doc_id, "section": chunks[i].section, "score": float(dense[i])} for i in order]

    return search, len(chunks)


def lambda_searcher():
    sys.path.insert(0, str(HERE.parent / "scripts"))
    from _common import aws_session, tf_outputs

    out = tf_outputs()
    client = aws_session().client("lambda")

    def search(query: str, k: int):
        resp = client.invoke(FunctionName=out["embedding_function_name"],
                             Payload=json.dumps({"op": "search", "query": query, "top_k": k}).encode())
        body = json.loads(resp["Payload"].read())
        if not body.get("ok"):
            raise SystemExit(f"search failed: {body}")
        return body["results"]

    return search, None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["local", "lambda"], default="lambda")
    parser.add_argument("--model-dir", default=str(HERE.parent / ".cache" / "bge-small-en-v1.5"))
    parser.add_argument("--dense-only", action="store_true", help="local mode: disable BM25 fusion (baseline)")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--queries", default=str(HERE / "retrieval_queries.json"))
    parser.add_argument("--out", default=str(HERE / "results"))
    args = parser.parse_args()

    search, n_chunks = local_searcher(args.model_dir, args.dense_only) if args.mode == "local" else lambda_searcher()
    cases = json.loads(Path(args.queries).read_text(encoding="utf-8"))["queries"]

    rows, passed, top1, exact = [], 0, 0, 0
    for case in cases:
        hits = search(case["query"], args.top_k)
        good = {case["expected"], *case.get("also_acceptable", [])}
        top = hits[0]["document"] if hits else None
        ok = any(h["document"] in good for h in hits)
        passed += ok
        top1 += top in good
        exact += top == case["expected"]
        rows.append({**case, "top_document": top, "pass": ok, "top1_pass": top in good, "hits": hits})
        mark = "PASS" if ok else "FAIL"
        ranked = ", ".join(f"{h['document']}" for h in hits)
        print(f"[{mark}] {case['query']}\n        ranked: {ranked}")

    summary = {
        "mode": args.mode + ("-dense-only" if args.dense_only else "-hybrid"),
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "chunks_indexed": n_chunks,
        "queries": len(cases),
        f"pass_top{args.top_k}": passed,
        f"pass_rate_top{args.top_k}": round(passed / len(cases), 3),
        "pass_top1": top1,
        "pass_rate_top1": round(top1 / len(cases), 3),
        "top1_is_primary_document": exact,
    }
    print(json.dumps(summary, indent=2))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (out_dir / f"retrieval-{summary['mode']}-{stamp}.json").write_text(json.dumps({"summary": summary, "results": rows}, indent=2), encoding="utf-8")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())

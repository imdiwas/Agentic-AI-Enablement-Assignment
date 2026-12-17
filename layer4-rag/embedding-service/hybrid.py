"""Reciprocal Rank Fusion of the dense and BM25 result lists.

Fusion runs in the Lambda (not inside Qdrant) so the deployed ranking is
exactly the one measured by layer4-rag/eval_retrieval.py.
"""

from __future__ import annotations

RRF_K = 60
CANDIDATES = 20


def rrf_fuse(ranked_lists: list[list], k: int = RRF_K) -> list[tuple]:
    """ranked_lists: lists of point IDs, best first. Returns [(id, score)] best first."""
    scores: dict = {}
    for ranked in ranked_lists:
        for rank, point_id in enumerate(ranked):
            scores[point_id] = scores.get(point_id, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)

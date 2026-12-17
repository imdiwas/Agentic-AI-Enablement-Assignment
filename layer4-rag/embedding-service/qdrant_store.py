"""Minimal Qdrant REST client (no extra dependency beyond urllib3).

Collection layout: a named dense vector "dense" (cosine) and a sparse vector
"bm25" with the IDF modifier, so Qdrant computes BM25 IDF over the corpus.
"""

from __future__ import annotations

import json
from typing import Any

import urllib3

DENSE = "dense"
SPARSE = "bm25"


class VectorStoreUnavailable(Exception):
    pass


class QdrantStore:
    def __init__(self, url: str, collection: str, api_key: str | None = None, timeout: float = 3.0):
        self.url = url.rstrip("/")
        self.collection = collection
        self.headers = {"Content-Type": "application/json"}
        if api_key:
            self.headers["api-key"] = api_key
        self.http = urllib3.PoolManager(
            timeout=urllib3.Timeout(connect=timeout, read=10.0),
            retries=urllib3.Retry(total=1, connect=1, read=0, backoff_factor=0.2),
        )

    def _request(self, method: str, path: str, body: Any = None, ok_404: bool = False) -> dict:
        try:
            resp = self.http.request(
                method,
                f"{self.url}{path}",
                body=json.dumps(body).encode() if body is not None else None,
                headers=self.headers,
            )
        except urllib3.exceptions.HTTPError as exc:
            raise VectorStoreUnavailable(f"Qdrant unreachable at {self.url}: {exc}") from exc
        if resp.status == 404 and ok_404:
            return {}
        if resp.status >= 300:
            raise VectorStoreUnavailable(f"Qdrant {method} {path} returned {resp.status}: {resp.data[:300]!r}")
        return json.loads(resp.data or b"{}")

    def health(self) -> dict:
        info = self._request("GET", "/")
        collection = self._request("GET", f"/collections/{self.collection}", ok_404=True)
        return {
            "qdrant_version": info.get("version"),
            "collection": self.collection,
            "points": (collection.get("result") or {}).get("points_count"),
        }

    def recreate(self, dimension: int) -> None:
        self._request("DELETE", f"/collections/{self.collection}", ok_404=True)
        self._request("PUT", f"/collections/{self.collection}", {
            "vectors": {DENSE: {"size": dimension, "distance": "Cosine"}},
            "sparse_vectors": {SPARSE: {"modifier": "idf"}},
        })
        self._request("PUT", f"/collections/{self.collection}/index", {"field_name": "doc_id", "field_schema": "keyword"})

    def upsert(self, points: list[dict]) -> None:
        self._request("PUT", f"/collections/{self.collection}/points?wait=true", {"points": points})

    def search_both(self, dense: list[float], sparse: dict | None, limit: int) -> tuple[list[dict], list[dict]]:
        """One round trip: dense and sparse candidate lists (best first)."""
        searches = [{"query": dense, "using": DENSE, "limit": limit, "with_payload": True}]
        if sparse and sparse.get("indices"):
            searches.append({"query": sparse, "using": SPARSE, "limit": limit, "with_payload": True})
        result = self._request("POST", f"/collections/{self.collection}/points/query/batch", {"searches": searches}).get("result") or []
        lists = [
            [{"id": p["id"], "score": p["score"], "payload": p.get("payload") or {}} for p in (r.get("points") or [])]
            for r in result
        ]
        return lists[0] if lists else [], lists[1] if len(lists) > 1 else []

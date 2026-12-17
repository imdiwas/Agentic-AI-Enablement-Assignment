"""Keyword (BM25) side of the hybrid search.

Dense embeddings miss queries whose meaning hinges on one specific word
("auto-pay", "bounced check"). The Lambda therefore also builds sparse BM25
term vectors, which Qdrant stores next to the dense vectors and fuses with
Reciprocal Rank Fusion at query time.

Terms are hashed to stable 31-bit integer IDs so no vocabulary has to be
stored. Qdrant applies the IDF part itself (sparse vector modifier "idf");
the client sends the BM25 term-frequency saturation weights.
"""

from __future__ import annotations

import math
import re
import zlib
from collections import Counter

STOPWORDS = set(
    "a an the and or of to in on for is are am i my me you your we our it its be do does did can will would "
    "should if at by with from this that what how when where who which as so not no yes have has had get got "
    "there their they them than then any all also just about into out up".split()
)
_SUFFIXES = ("ingly", "edly", "ies", "ing", "ed", "es", "ly", "s")


def _stem(word: str) -> str:
    for suffix in _SUFFIXES:
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[: -len(suffix)] + ("y" if suffix == "ies" else "")
    return word


def tokenize(text: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


def term_id(term: str) -> int:
    return zlib.crc32(term.encode("utf-8")) & 0x7FFFFFFF


def document_sparse_vector(text: str, avg_len: float, k1: float = 1.2, b: float = 0.75) -> dict:
    """BM25 document-side weights (IDF is applied by Qdrant)."""
    tokens = tokenize(text)
    counts = Counter(tokens)
    norm = k1 * (1 - b + b * len(tokens) / max(avg_len, 1.0))
    weights: dict[int, float] = {}
    for term, tf in counts.items():
        tid = term_id(term)
        weights[tid] = weights.get(tid, 0.0) + tf * (k1 + 1) / (tf + norm)
    return {"indices": list(weights), "values": [round(v, 6) for v in weights.values()]}


def query_sparse_vector(text: str) -> dict:
    ids = sorted({term_id(t) for t in tokenize(text)})
    return {"indices": ids, "values": [1.0] * len(ids)}


class Bm25Index:
    """In-memory BM25, used by the offline retrieval evaluation (same tokenizer)."""

    def __init__(self, texts: list[str], k1: float = 1.2, b: float = 0.75):
        self.docs = [tokenize(t) for t in texts]
        self.k1, self.b = k1, b
        self.avg_len = sum(map(len, self.docs)) / max(len(self.docs), 1)
        self.df = Counter(term for doc in self.docs for term in set(doc))

    def scores(self, query: str):
        import numpy as np

        n = len(self.docs)
        out = np.zeros(n)
        for j, doc in enumerate(self.docs):
            tf = Counter(doc)
            norm = self.k1 * (1 - self.b + self.b * len(doc) / self.avg_len)
            for term in set(tokenize(query)):
                if term in tf:
                    idf = math.log((n - self.df[term] + 0.5) / (self.df[term] + 0.5) + 1)
                    out[j] += idf * tf[term] * (self.k1 + 1) / (tf[term] + norm)
        return out

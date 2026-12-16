"""Hybrid retrieval: vector + BM25, fused with Reciprocal Rank Fusion (ADR 006).

RRF uses only RANKS, never raw scores, because cosine (0..1) and BM25 (0..~15) aren't comparable.
"""

RRF_K = 60   # from the original RRF paper; flattens the gap between neighbouring ranks


def rrf(ranked_lists: list[list[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Each list = chunk_ids, best first. Returns (chunk_id, fused_score), best first."""
    scores: dict[str, float] = {}
    for ranking in ranked_lists:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (k + rank)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)


class HybridSearcher:
    """Fetch `fetch_k` from each method, fuse with RRF, return the top `k` chunks."""

    def __init__(self, embedder, vector_store, bm25, fetch_k: int = 20):
        self.embedder, self.store, self.bm25, self.fetch_k = embedder, vector_store, bm25, fetch_k

    def vector(self, query: str, k: int) -> list[dict]:
        return self.store.search(self.embedder.embed_query(query), k)

    def keyword(self, query: str, k: int) -> list[dict]:
        return self.bm25.search(query, k)

    def hybrid(self, query: str, k: int = 5) -> list[dict]:
        vec = self.vector(query, self.fetch_k)
        kw = self.keyword(query, self.fetch_k)
        by_id = {h["chunk_id"]: h for h in vec + kw}
        fused = rrf([[h["chunk_id"] for h in vec], [h["chunk_id"] for h in kw]])
        return [{**by_id[cid], "score": s} for cid, s in fused[:k]]

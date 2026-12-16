"""BM25 keyword search, written from scratch (ADR 006). Pair-written; spec = tests/test_bm25.py."""

import math
import re
import unicodedata
from collections import Counter

# Filler words: question words are RARE in wiki prose, so BM25 would wrongly reward them.
STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "at", "for", "with", "by", "is", "are",
    "was", "were", "be", "been", "it", "its", "he", "she", "his", "her", "they", "their", "s",
    "why", "what", "who", "whom", "which", "when", "where", "how", "did", "does", "do",
}
_WORD = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    # "Bell-mère" -> NFKD splits "è" into "e" + accent mark -> drop the mark -> "bell-mere"
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return [w for w in _WORD.findall(text.lower()) if w not in STOPWORDS]


class BM25:
    def __init__(self, docs: list[dict], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = {d["chunk_id"]: d for d in docs}
        self.doc_len: dict[str, int] = {}             # chunk_id -> number of tokens
        self.index: dict[str, dict[str, int]] = {}    # word -> {chunk_id: count}   (inverted index)

        for d in docs:
            tokens = tokenize(d["text"])
            self.doc_len[d["chunk_id"]] = len(tokens)
            for word, count in Counter(tokens).items():
                self.index.setdefault(word, {})[d["chunk_id"]] = count

        self.N = len(docs)
        self.avgdl = sum(self.doc_len.values()) / self.N if self.N else 0.0

    def idf(self, word: str) -> float:
        """Rarity: in few chunks -> big; in almost all chunks -> close to 0 (never negative)."""
        df = len(self.index.get(word, {}))            # how many chunks contain the word
        return math.log((self.N - df + 0.5) / (df + 0.5) + 1)

    def search(self, query: str, k: int = 5) -> list[dict]:
        scores: dict[str, float] = {}
        for word in set(tokenize(query)):
            postings = self.index.get(word)
            if not postings:
                continue                               # word in no chunk -> contributes nothing
            idf = self.idf(word)
            for chunk_id, tf in postings.items():      # ONLY chunks containing the word
                # length penalty: > 1 for chunks longer than average, < 1 for shorter ones
                length_norm = 1 - self.b + self.b * self.doc_len[chunk_id] / self.avgdl
                # saturation: tf=1 -> 1.0x, tf=2 -> ~1.4x, ... never above (k1 + 1)
                tf_part = tf * (self.k1 + 1) / (tf + self.k1 * length_norm)
                scores[chunk_id] = scores.get(chunk_id, 0.0) + idf * tf_part

        top = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:k]
        return [{"chunk_id": cid, "score": s, **self.docs[cid]} for cid, s in top]

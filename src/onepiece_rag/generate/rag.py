"""The full RAG pipeline: retrieve -> prompt -> LLM -> citations, with per-step timings.

Timings are Day 5 "lite" observability: every answer reports where the time went.
"""

import json
import time

from onepiece_rag.embeddings.embedder import Embedder
from onepiece_rag.generate.citations import extract_citations
from onepiece_rag.generate.llm import LLM
from onepiece_rag.generate.prompt import SYSTEM_PROMPT, build_user_message
from onepiece_rag.index import CHROMA_DIR, CHUNKS_FILE
from onepiece_rag.search.bm25 import BM25
from onepiece_rag.search.hybrid import HybridSearcher
from onepiece_rag.search.vector_store import VectorStore


class RAG:
    def __init__(self):
        docs = [json.loads(line) for line in CHUNKS_FILE.open(encoding="utf-8")]
        self.searcher = HybridSearcher(Embedder(), VectorStore(CHROMA_DIR), BM25(docs))
        self.llm = LLM()

    def ask(self, question: str, k: int = 5) -> dict:
        t0 = time.perf_counter()
        chunks = self.searcher.hybrid(question, k)
        t1 = time.perf_counter()
        out = self.llm.complete(SYSTEM_PROMPT, build_user_message(question, chunks))
        t2 = time.perf_counter()
        cites = extract_citations(out["text"], chunks)
        t3 = time.perf_counter()
        return {
            "question": question,
            **cites,                                   # includes the normalised "answer"
            "retrieved": [c["chunk_id"] for c in chunks],
            "model": out["model"],
            "tokens": {"prompt": out["prompt_tokens"], "completion": out["completion_tokens"]},
            "latency_ms": {
                "retrieve": round((t1 - t0) * 1000),
                "generate": round((t2 - t1) * 1000),
                "cite": round((t3 - t2) * 1000),
                "total": round((t3 - t0) * 1000),
            },
        }

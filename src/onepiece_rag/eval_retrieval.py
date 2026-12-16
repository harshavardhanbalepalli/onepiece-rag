"""Retrieval eval: hit@k for BM25 vs vector vs hybrid on eval/questions.jsonl (ADR 006).

Run:  uv run python -m onepiece_rag.eval_retrieval [--k 5]
"""

import argparse
import json
from pathlib import Path

from onepiece_rag.embeddings.embedder import Embedder
from onepiece_rag.index import CHROMA_DIR, CHUNKS_FILE
from onepiece_rag.search.bm25 import BM25
from onepiece_rag.search.hybrid import HybridSearcher
from onepiece_rag.search.vector_store import VectorStore

QUESTIONS = Path(__file__).resolve().parents[2] / "eval" / "questions.jsonl"


def is_hit(chunk: dict, q: dict) -> bool:
    """Right character's pages (any subpage) AND the answer phrase is in the text."""
    return (chunk["page_title"].split("/")[0] == q["page"]
            and q["answer"].lower() in chunk["text"].lower())


def first_hit_rank(results: list[dict], q: dict) -> int | None:
    """1-based rank of the first correct chunk, or None if no hit."""
    return next((i for i, c in enumerate(results, 1) if is_hit(c, q)), None)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--k", type=int, default=5)
    k = p.parse_args().k

    questions = [q for q in map(json.loads, QUESTIONS.open()) if q.get("answer")]
    docs = [json.loads(line) for line in CHUNKS_FILE.open()]
    hs = HybridSearcher(Embedder(), VectorStore(CHROMA_DIR), BM25(docs))
    methods = {"bm25": hs.keyword, "vector": hs.vector, "hybrid": hs.hybrid}

    ranks = {m: [] for m in methods}
    print(f"{'Q':>3}  {'bm25':>5} {'vector':>6} {'hybrid':>6}  question")
    for q in questions:
        row = {m: first_hit_rank(fn(q["question"], k), q) for m, fn in methods.items()}
        for m, r in row.items():
            ranks[m].append(r)
        cells = "  ".join(f"{(str(r) if r else '-'):>5}" for r in row.values())
        print(f"{q['id']:>3}  {cells}  {q['question']}")

    n = len(questions)
    print(f"\nhit@{k} over {n} questions   (cell = rank of first correct chunk, '-' = miss)")
    for m, rs in ranks.items():
        hits = sum(r is not None for r in rs)
        mrr = sum(1 / r for r in rs if r) / n        # rewards finding it at rank 1 over rank 5
        print(f"  {m:7} hit@{k} = {hits:2}/{n} ({hits / n:.0%})   MRR = {mrr:.2f}")


if __name__ == "__main__":
    main()

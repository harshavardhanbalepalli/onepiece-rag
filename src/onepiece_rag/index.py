"""Build the indexes: processed pages -> chunks -> embeddings -> Chroma.

Run:    uv run python -m onepiece_rag.index
Query:  uv run python -m onepiece_rag.index --query "Who gave Luffy his straw hat?"

Also writes data/chunks.jsonl: the single source of chunks that BM25 (Day 3) indexes too,
so vector search and keyword search see exactly the same chunk ids.
"""

import argparse
import json
import time
from pathlib import Path

from onepiece_rag.chunking.chunker import chunk_page
from onepiece_rag.embeddings.embedder import Embedder
from onepiece_rag.search.vector_store import VectorStore, embedding_text

DATA = Path(__file__).resolve().parents[2] / "data"
CHUNKS_FILE = DATA / "chunks.jsonl"
CHROMA_DIR = DATA / "chroma"


def build_chunks() -> list[dict]:
    records = []
    for f in sorted((DATA / "processed").glob("*.json")):
        records += chunk_page(json.loads(f.read_text(encoding="utf-8")))
    with CHUNKS_FILE.open("w", encoding="utf-8") as out:
        for r in records:
            out.write(json.dumps(r, ensure_ascii=False) + "\n")
    return records


def build_index() -> None:
    t0 = time.perf_counter()
    records = build_chunks()
    print(f"chunked: {len(records)} chunks -> {CHUNKS_FILE.name} ({time.perf_counter() - t0:.1f}s)")

    t1 = time.perf_counter()
    embedder = Embedder()
    vectors = embedder.embed_passages(embedding_text(r) for r in records)
    print(f"embedded: {len(vectors)} x {len(vectors[0])}-dim ({time.perf_counter() - t1:.1f}s)")

    store = VectorStore(CHROMA_DIR)
    store.upsert(records, vectors)
    print(f"chroma: {store.count()} vectors in {CHROMA_DIR}")


def query(q: str, k: int = 5) -> None:
    hits = VectorStore(CHROMA_DIR).search(Embedder().embed_query(q), k)
    print(f"\nQ: {q}")
    for i, h in enumerate(hits, 1):
        print(f" {i}. {h['score']:.3f}  [{h['page_title']} :: {h['section_path']}]")
        print(f"      {h['text'][:150]!r}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--query", "-q", action="append", help="search instead of building (repeatable)")
    args = p.parse_args()
    if args.query:
        for q in args.query:
            query(q)
    else:
        build_index()


if __name__ == "__main__":
    main()

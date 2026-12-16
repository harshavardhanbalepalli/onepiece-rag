"""Chroma vector store, running in-process and persisted to data/chroma/ (ADR 005).

Distance is cosine (Chroma's default is L2). Chroma returns cosine DISTANCE = 1 - similarity,
so smaller = closer; we convert back to similarity for readability.
"""

from pathlib import Path

import chromadb

COLLECTION = "onepiece_chunks"
METADATA_KEYS = ("page_title", "url", "section_path", "chunk_index", "n_chunks")


def embedding_text(record: dict) -> str:
    """What actually gets embedded: a context header + the chunk.
    The header puts WHO/WHERE into the vector, so a chunk that only says "he" still
    carries "Monkey D. Luffy / History > Past > Childhood"."""
    return f"{record['page_title']} | {record['section_path']}\n{record['text']}"


class VectorStore:
    def __init__(self, path: Path):
        self.client = chromadb.PersistentClient(path=str(path))
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION, configuration={"hnsw": {"space": "cosine"}}
        )

    def upsert(self, records: list[dict], embeddings: list[list[float]], batch_size: int = 256) -> None:
        """Upsert = insert or overwrite by id -> re-indexing is idempotent (deterministic chunk_ids)."""
        for i in range(0, len(records), batch_size):
            batch, vecs = records[i:i + batch_size], embeddings[i:i + batch_size]
            self.collection.upsert(
                ids=[r["chunk_id"] for r in batch],
                embeddings=vecs,
                documents=[r["text"] for r in batch],
                metadatas=[{k: r[k] for k in METADATA_KEYS} for r in batch],
            )

    def search(self, query_embedding: list[float], k: int = 5) -> list[dict]:
        res = self.collection.query(query_embeddings=[query_embedding], n_results=k)
        return [
            {"chunk_id": cid, "score": 1 - dist, "text": doc, **meta}
            for cid, dist, doc, meta in zip(
                res["ids"][0], res["distances"][0], res["documents"][0], res["metadatas"][0]
            )
        ]

    def count(self) -> int:
        return self.collection.count()

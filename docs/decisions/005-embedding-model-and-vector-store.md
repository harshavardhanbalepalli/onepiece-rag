# ADR 005: Embedding model + vector store  ·  2026-12-11  ·  Accepted

**Context:** 8GB M2, ₹0 budget, chunks up to 1,800 chars (~500 tokens). Every question must also be embedded at
query time by the SAME model, so the model choice affects every request, not just indexing.

**Options:**
- A) all-MiniLM-L6-v2 (Chroma's default): small and local / − 256-token limit (~1,000 chars) would truncate our median chunk.
- B) bge-small-en-v1.5 via fastembed: local, free, offline, 512 tokens, 384 dims / − lower quality than big API models; CPU-only indexing is slow.
- C) API model (e.g. Jina, as in the course): longer inputs, higher quality / − costs money, a network round trip on every question, and data leaves the machine.

**Decision:**
- bge-small-en-v1.5: fits our chunk size, free, offline.
- Each chunk is embedded with a "Page | Section" header, so the vector knows which page and section the chunk is
  about (a chunk saying "he left" still carries "Luffy › History"). Citation info comes from the chunk's metadata
  (page_title, url, section_path), not from the header.
- Vector store: Chroma in-process, cosine distance, persisted to data/chroma/ (no server).

**Consequences:**
- **+** Queries embed in milliseconds with no network; zero cost; works offline.
- **−** Indexing 2,926 chunks took 314 s on CPU; quality is below large API models.
- **⚠** Chunks and queries must use the same model; switching models means re-embedding everything → the model name is one constant in embedder.py; re-run index.py after any change.
- **⚠** Every chunker change re-embeds all chunks → future: a cache keyed on hash(model + chunk text) re-embeds only changed chunks.

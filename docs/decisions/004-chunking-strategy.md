# ADR 004: Chunking strategy  ·  2026-12-11  ·  Accepted

**Context:** Wiki sections range from 7 to 33,100 chars (median ~2,077), but the embedding model reads at most
512 tokens and silently truncates the rest. Every chunk must also keep its page + section for citations.

**Options:**
- A) Fixed-size: easy to implement / − one topic gets split across chunks; 55% of chunks were cut mid-sentence.
- B) Section-based only: related info stays in one chunk / − long sections exceed the 512-token limit, and sizes are wildly uneven.
- C) Hybrid (section → paragraph → sentence → word): every chunk fits the limit with no hard cuts / − more complex than A or B.

**Decision:**
- Hybrid chunking: stays under the embedding token limit and never cuts mid-sentence.
- Max 1,800 chars, overlap ≤ 200 chars of whole sentences (usually the last 1–2), min tail 300. A section that
  doesn't fit is split by paragraphs, then sentences, then words.
- Whole short sections are always kept (they're complete facts, e.g. Brook › Family, 325 chars). Only the
  leftover tail of a split section (< 300 chars) is merged into the previous chunk.

**Consequences:**
- **+** 2,926 chunks, 0 cut mid-sentence; the largest is 498 tokens (under 512), so nothing is truncated.
- **−** Chunks are only ~72% full (median 1,295 chars), so there are more chunks to embed and search than with fixed-size (2,639).
- **⚠** Little headroom: 498 of 512 tokens, and name-heavy text uses more tokens per char → re-check the max token count after any chunker or header change.
- **⚠** Every chunker change means ~5 min of re-embedding → unit tests (13) catch regressions before re-indexing.

# ADR 006: Hybrid retrieval (BM25 + vector, RRF)  ·  2026-12-16  ·  Accepted

**Context:** BM25 matches exact words but misses meaning ("eat" ≠ "ate"); vectors match meaning but blur on rare
names and numbers. The choice is made by measurement on 20 eval questions (hit@5 + MRR), not by intuition.

**Options:**
- A) BM25 only: good for direct questions with exact names / − no notion of similar meaning (cat vs kitten).
- B) Vector only: works when the question is phrased differently from the text / − fails on rare names and numbers, where the vector gets blurry.
- C) Hybrid: both, fused with RRF; each fills the other's gaps / − runs two searches per question and adds a fusion step.

**Decision:**
- Hybrid, by the numbers: BM25 14/20 (MRR 0.55) · vector 16/20 (0.59) · **hybrid 17/20 (0.73)**.
- Take the top 20 from each search (up to 40 candidates; fewer when both find the same chunk), give each chunk
  1/(60 + rank) from each list it appears in, add them, and keep the top 5.
- RRF uses ranks, not scores: cosine is 0–1 while BM25 is usually two digits, so adding raw scores would make
  hybrid "BM25 with extra steps".

**Consequences:**
- **+** The biggest gain is MRR (0.59 → 0.73): the right chunk lands at #1 more often. Q3 and Q19 were found only
  by hybrid, because the answer was mid-ranked in BOTH lists.
- **−** Fusion can drop a chunk that only one method liked: Q7 was vector #4, but lost in hybrid.
The − is Q7 ("How is Brook still alive?"). Vector search had the answer at #4, BM25 didn't have it at all, and RRF pushed it out of the top 5. Fusion rewards agreement, so a chunk that only one method found can get dropped. That's the cost an interviewer will ask about.
- **⚠** Hybrid beats vector by just one question (noise at n = 20), and the automatic hit check over-counts (manual ≈ 13/20)
  → treat MRR as the main signal; grade answers on Day 5; grow the eval set.
- **⚠** BM25 has no stemming ("eat" ≠ "ate") → vectors cover it inside hybrid; add a stemmer only if the eval shows misses.

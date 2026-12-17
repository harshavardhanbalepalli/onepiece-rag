# ADR 007: LLM + prompt strictness  ·  2026-12-16  ·  Accepted

**Context:** 8GB M2, ₹0 budget. Answers must come ONLY from the 5 retrieved chunks, with [n] citations, and
unanswerable questions must be refused honestly instead of invented.

**Options (model):**
- A) Ollama llama3.2:1b, local: free, offline, data stays on the machine / slow on 8GB, weak at following grounding rules.
- B) Groq API, openai/gpt-oss-120b: ~1 s answers, strong, free tier / data leaves the machine, rate limits, vendor can drop
  models (Groq shut down Llama 3.x on the free tier in Aug 2026).
- C) Groq gpt-oss-20b: same key, its own rate limit, faster / weaker reasoning.

**Options (strictness):**
- a) Strict: refuse unless the sources fully answer.
- b) Lenient: may fill gaps from the model's own knowledge / invented, uncited facts.
- c) Strict, but answer the supported part and say what isn't covered.

**Decision:**
- Model B (gpt-oss-120b on Groq): better reasoning than 20b, and the free tier is enough for our use, which fits ₹0.
  The model name is the GROQ_MODEL env var, so switching to 20b is one line.
- Strictness c: the LLM must not invent, but a partial answer is still useful if it says what's missing.
- temperature 0 → the same question gives (nearly) the same answer, which evals need, and no "creative" additions;
  reasoning_effort "low" → grounded QA needs little thinking, so latency stays low.

**Consequences:**
- **+** Grounded, cited answers in ~0.6–2.8 s at $0; Day 5: 2/2 unanswerable refused; Q22 shows option c working
  ("scar mentioned, cause not given").
- **−** Every question's prompt (+ 5 chunks) leaves the machine, and we depend on Groq keeping the model available.
- **−** A strong model can still pick the wrong fact when the evidence is right there (Q4 Garp vs Dadan, Q19) →
  the prompt alone can't guarantee correctness.
- **⚠** Free-tier tokens/min run out → 11–16 s silent retries → SDK retries (max_retries=3) + 15 s pacing in evals;
  fall back to 20b (separate limit); /ask returns 502 if all retries fail.
- **⚠** Model drifts from the citation format (wrote 【2】 / 【1†L1-L4】) → normalize_citations() + a test.

# ADR 008: Answer grading + tracing  ·  2026-12-17  ·  Accepted

**Context:** Retrieval hit@5 doesn't say whether the ANSWER is right, and a wrong answer can be a retrieval OR a
generation failure; we need to know which to fix it. We also need per-step timings and inputs to debug,
and Day 6's agent loops make that harder.

**Options (grading):**
- a) Manual only: accurate / slow, not repeatable after every change.
- b) LLM-as-judge only: fast, repeatable / can be wrong or biased, must itself be checked.
- c) Both: grade by hand, run the judge on the same set, measure agreement.

**Options (tracing):**
- 1) Keep our latency_ms logs: free, nothing new / no history, no prompt view, no tree for the agent.
- 2) Own SQLite traces/spans/scores tables: learn the internals / ~2–3 h, context propagation + a viewer to build.
- 3) Langfuse Cloud: UI, trace tree, scores, sessions in ~45 min / third party, data leaves the machine, free-tier limits.

**Decision:**
- Grading c: a and b each have obvious weaknesses, so the judge is calibrated against my manual grades. If agreement
  is high, it grades future runs; if low, fix the rubric first, then try another model.
- The judge gets the question, MY reference answer, the system's answer and the rubric (eval/judge_rubric.md), and
  replies with reasoning first, then 0/1. Judge model = gpt-oss-120b, the same as the answerer (stronger than 20b).
- Tracing 3 (Langfuse): I'm behind schedule, it gives a ready UI and the trace tree Day 6 needs; building it myself
  would cost hours on the least educational part (the viewer).

**Consequences:**
- **+** Baseline: human 16/20 + 2/2 unanswerable; judge agreement 21/22 (95%), so future runs (agent vs RAG) get
  graded in ~2 min instead of by hand. Traces split the failures: Q4/Q19 generation, Q15/Q20 retrieval.
- **+** Calibration also fixed 2 of MY labels (Q8, Q15), and showed the old "expected" keywords were too thin →
  reference answers.
- **−** Prompts go to a third party; judging doubles token usage; the judge grades its own model's answers
  (self-preference bias).
- **⚠** Judge is unstable on borderline items (Q8: 1 then 0, same input, temperature 0) → majority of 3 runs, or
  human review for borderline cases.
- **⚠** n = 22 is small → stop tuning the rubric (overfitting); grow the eval set instead.
- **⚠** Spans lost when an upload timed out (Q8) → LANGFUSE_TIMEOUT 20 + results also saved locally.
  Free tier allows 50 score deletes/day → fixed score_id, so re-runs overwrite instead of duplicating.

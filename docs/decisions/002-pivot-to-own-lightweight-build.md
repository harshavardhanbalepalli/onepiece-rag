# ADR 002: Pivot from the course stack to my own lightweight build

- **Date:** 2026-12-08
- **Status:** Accepted (supersedes ADR 001)

## Context
Even with ADR 001's hybrid setup, the course stack on an 8GB M2 meant most of my time
went to keeping containers alive (memory, disk, restarts) instead of on RAG itself.
The concepts I actually want to understand from the inside are **chunking,
embeddings, retrieval (BM25, hybrid, RRF), grounding, tracing and LangGraph agents**.
None of them needs OpenSearch, Airflow or self-hosted Langfuse. Time is fixed: a
6-day plan (Dec 8–13) before my Iceberg project starts on Dec 14.

## Options
1. **A. Keep running the course stack (ADR 001 option B)**: + production-like infra,
   ready-made code / − RAM fights eat the hours; OpenSearch does BM25 and hybrid
   fusion for me, so I'd read about them, not write them; the repo is a fork, not mine.
2. **B. My own lightweight build on One Piece Wiki**: + everything runs in one Python
   process; I write the core (chunker, BM25, RRF, eval, agent logic); a domain I know
   well, so I can write trustworthy eval questions; an original repo / − less
   practice running heavy infrastructure; no direct Teradata relevance.
3. **C. Own build on a work-relevant corpus (e.g. Apache Iceberg docs)**: + clean
   Markdown sections, directly relevant to the OTF team / − I'd learn Iceberg and RAG
   at the same time, and couldn't yet judge whether answers are correct.

## Decision
**Option B.**
- **Stack:** Python 3.12 + `uv`, Chroma in-process, my own BM25 + RRF, Groq or local
  Ollama for the LLM, Langfuse Cloud, LangGraph, FastAPI. No Docker unless an ADR
  justifies it.
- **Why:** the course stack spends my RAM and hours on running services, and hides
  the algorithms I want to learn (BM25 scoring, hybrid fusion) behind OpenSearch.
  Building it myself puts the time on the internals.
- **Course repo:** kept as a read-only reference; compare against it only for the
  chunker, RRF and the agent.

## Consequences
- **Gains:** more learning per hour; every core piece written and explainable by me;
  runs comfortably on 8GB; an original project.
- **Give-ups:** no hands-on OpenSearch (index mappings, sharding, its BM25/kNN
  tuning) or Airflow (scheduling, retries as DAGs) experience; my versions won't scale
  like production engines.
- **Risks → mitigations:**
  - Hand-written BM25/RRF has bugs a library wouldn't → unit tests + a hit@k eval that
    compares BM25 vs vector vs hybrid.
  - Weaker infra story for interviews → Docker basics already learned (CLAUDE.md §7);
    can say why each heavy service was unnecessary at this scale.
  - One Piece isn't relevant to Teradata → the Iceberg SQL agent (from Dec 14) is the
    CV project; this one supplies its patterns (retrieval, tracing, eval, LangGraph).

# One Piece RAG

A question-answering assistant over the One Piece Wiki, built from scratch to learn
how RAG works from the inside: chunking, embeddings, hybrid retrieval, grounded
answers with citations, tracing, and a LangGraph agent.

> **Q:** Who gave Luffy his straw hat?
> **A:** Shanks … *[Monkey D. Luffy/History › Past › Childhood]*

## Status

| Day | Stage | Status |
|---|---|---|
| 1 | Ingestion: wiki → clean sections (JSON) | ✅ |
| 2 | Chunking (hybrid, 2,926 chunks) + bge-small embeddings + Chroma | ✅ |
| 3 | BM25 + RRF hybrid retrieval + retrieval eval | ✅ |
| 4 | Grounded answers with citations (Groq `gpt-oss-120b`) + FastAPI `/ask` | ✅ |
| 5 | Langfuse tracing + answer-quality eval | ⏳ |
| 6 | LangGraph agent | ⏳ |

## Architecture (target)

```
Wiki API → ingest (raw → clean sections) → chunk → embed → Chroma (vectors)
                                                  └→ BM25 index (keywords)
Question → hybrid retrieval (vector + BM25, fused with RRF) → prompt with sources
        → LLM answer + citations → FastAPI /ask
```

## Quick start

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run python -m onepiece_rag.ingest.run                  # fetch + clean (~90 s first run)
uv run python -m onepiece_rag.ingest.run --transform-only # re-clean from cache, no network
uv run python -m onepiece_rag.index                       # chunk + embed + store in Chroma (~5 min)
uv run python -m onepiece_rag.eval_retrieval              # hit@5 for BM25 vs vector vs hybrid
cp .env.example .env                                      # then add your GROQ_API_KEY
uv run fastapi dev src/onepiece_rag/api/app.py            # POST /ask at http://127.0.0.1:8000/docs
uv run pytest                                             # unit tests
```

## Results so far (20 eval questions)

| Retrieval | hit@5 | MRR |
|---|---|---|
| BM25 | 14/20 | 0.55 |
| Vector (bge-small) | 16/20 | 0.59 |
| **Hybrid (RRF)** | **17/20** | **0.73** |

hit@5 uses an automatic "right page + answer phrase" check, which over-counts: manual
review puts hybrid closer to 13/20. Answer-quality grading comes on Day 5.

Ingestion collects 63 pages (the 10 Straw Hats: main page plus History, Abilities and
Powers, Personality and Relationships subpages; anime filler excluded) into
`data/raw/` (untouched API responses) and `data/processed/` (clean, citable sections).
Re-runs are idempotent.

## Design decisions

| ADR | Decision |
|---|---|
| [001](docs/decisions/001-where-services-run.md) | Where the course's services run (superseded) |
| [002](docs/decisions/002-pivot-to-own-lightweight-build.md) | Pivot to my own lightweight build |
| [003](docs/decisions/003-data-source-and-ingestion.md) | Data source and ingestion |
| [004](docs/decisions/004-chunking-strategy.md) | Hybrid chunking: 1,800 chars, sentence overlap |
| [005](docs/decisions/005-embedding-model-and-vector-store.md) | bge-small embeddings + Chroma |
| [006](docs/decisions/006-hybrid-retrieval.md) | Hybrid retrieval (BM25 + vector, RRF) |
| [007](docs/decisions/007-llm-and-prompt-strictness.md) | LLM (gpt-oss-120b on Groq) + strict-but-partial prompt |
| [008](docs/decisions/008-answer-grading-and-tracing.md) | Human + calibrated LLM-judge grading, Langfuse tracing |

## Data and licence

Text comes from the **[One Piece Wiki](https://onepiece.fandom.com/)** on Fandom.
Community content there is available under **[CC BY-SA](https://creativecommons.org/licenses/by-sa/3.0/)**:
credit goes to the wiki's contributors. Each processed page keeps its source URL and
revision ID. Fetched data is not committed to this repository. No manga chapters,
scanlations or episode scripts are used.

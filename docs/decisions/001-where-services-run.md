# ADR 001: Where the course's services run

- **Date:** decided late Nov 2026 in the `production-agentic-rag-course` fork; recorded here 2026-12-08
- **Status:** Superseded by [ADR 002](002-pivot-to-own-lightweight-build.md)

## Context
The course stack is ~13 services (FastAPI, PostgreSQL, OpenSearch + Dashboards,
Ollama, Redis, Airflow, self-hosted Langfuse and its dependencies). My machine is a
MacBook Air M2 with **8GB RAM and 256GB SSD**, running containers through OrbStack.
Budget: ₹0. Goal: learn RAG internals and infrastructure, not just get a demo running.

## Options
1. **A. Everything local**: + no accounts, full control, max infra practice /
   − 13 services don't fit in 8GB; OpenSearch alone wants GBs of heap.
2. **B. Hybrid**: core services local, Langfuse in the cloud, skip Airflow and
   dashboards. + fits in RAM, keeps the core learning / − still several heavy
   containers; a free cloud account to manage.
3. **C. Everything on free cloud tiers**: + no local RAM pressure / − network round
   trips on every call, free tiers sleep or shut down, many accounts, code rewrites,
   less infra learning.
4. **D. Rent a bigger VM**: + runs the stack as designed / − costs money (no budget).

## Decision
**Option B.** Run the core locally (API, database, OpenSearch, Ollama), use Langfuse
Cloud for tracing, and skip Airflow (manual ingestion is enough to learn from) and the
dashboards.

## Consequences
- **Gains:** the stack fits on the machine; I still learn Docker Compose, service
  networking and healthchecks first-hand.
- **Give-ups:** no scheduled-ingestion practice (Airflow); tracing data lives with a
  third party.
- **Risks → mitigations:**
  - Memory pressure still freezes the Mac → OrbStack instead of Docker Desktop
    (returns RAM to macOS); stop services not needed for the current lesson.
  - Langfuse Cloud free tier limits → low traffic project; tracing is not on the
    critical path.
- **Outcome:** even B meant constantly fighting the hardware, which led to ADR 002.

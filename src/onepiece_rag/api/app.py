"""FastAPI app: POST /ask.

Run:  uv run fastapi dev src/onepiece_rag/api/app.py     -> http://127.0.0.1:8000/docs

Heavy objects (embedding model, Chroma, BM25 index) load ONCE at startup in `lifespan`,
not per request: loading the model takes seconds, a request should take ~1-2 s.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from onepiece_rag.generate.rag import RAG
from onepiece_rag.tracing import langfuse

state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["rag"] = RAG()
    yield
    langfuse.flush()  # send any traces still queued in the background before the server exits
    state.clear()


app = FastAPI(title="One Piece RAG", lifespan=lifespan)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500, examples=["Who gave Luffy his straw hat?"])
    k: int = Field(default=5, ge=1, le=10)


class Citation(BaseModel):
    n: int
    page_title: str
    section_path: str
    url: str
    chunk_id: str


class AskResponse(BaseModel):
    question: str
    answer: str
    citations: list[Citation]
    invalid_citations: list[int]
    unsupported_sentences: list[str]
    no_answer: bool
    retrieved: list[str]
    model: str
    tokens: dict
    latency_ms: dict
    trace_id: str | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "ready": "rag" in state}


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> dict:
    # plain `def` (not async): FastAPI runs it in a thread pool, so the blocking
    # LLM/HTTP call doesn't freeze the event loop for other requests.
    try:
        return state["rag"].ask(req.question, req.k)
    except Exception as exc:   # upstream failure (Groq down, rate limit after retries)
        raise HTTPException(status_code=502, detail=f"answer generation failed: {type(exc).__name__}") from exc

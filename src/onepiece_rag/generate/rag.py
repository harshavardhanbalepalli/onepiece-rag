"""The full RAG pipeline: retrieve -> prompt -> LLM -> citations, traced in Langfuse.

One question = one trace:
    answer-question        (span, root: input = question, output = final answer)
     ├─ retrieve-context   (retriever: which chunks hybrid search returned)
     ├─ generate-answer    (generation: model, prompt, tokens; created in llm.py)
     └─ extract-citations  (span: [n] -> page/section, plus warnings)
We still return latency_ms so /ask callers see timings without opening Langfuse.
"""

import json
import time

from onepiece_rag.embeddings.embedder import Embedder
from onepiece_rag.generate.citations import extract_citations
from onepiece_rag.generate.llm import LLM
from onepiece_rag.generate.prompt import SYSTEM_PROMPT, build_user_message
from onepiece_rag.index import CHROMA_DIR, CHUNKS_FILE
from onepiece_rag.search.bm25 import BM25
from onepiece_rag.search.hybrid import HybridSearcher
from onepiece_rag.search.vector_store import VectorStore
from onepiece_rag.tracing import langfuse


class RAG:
    def __init__(self):
        docs = [json.loads(line) for line in CHUNKS_FILE.open(encoding="utf-8")]
        self.searcher = HybridSearcher(Embedder(), VectorStore(CHROMA_DIR), BM25(docs))
        self.llm = LLM()

    def ask(self, question: str, k: int = 5) -> dict:
        with langfuse.start_as_current_observation(
            as_type="span", name="answer-question", input={"question": question},
        ) as root:
            t0 = time.perf_counter()
            with langfuse.start_as_current_observation(
                as_type="retriever", name="retrieve-context",
                input={"query": question}, metadata={"k": k, "fetch_k": self.searcher.fetch_k},
            ) as ret:
                chunks = self.searcher.hybrid(question, k)
                ret.update(output=[
                    {"chunk_id": c["chunk_id"], "rrf_score": round(c["score"], 4)} for c in chunks
                ])
            t1 = time.perf_counter()

            out = self.llm.complete(SYSTEM_PROMPT, build_user_message(question, chunks))
            t2 = time.perf_counter()

            with langfuse.start_as_current_observation(
                as_type="span", name="extract-citations", input={"raw_answer": out["text"]},
            ) as cit:
                cites = extract_citations(out["text"], chunks)
                cit.update(output=cites)
                if cites["invalid_citations"] or cites["unsupported_sentences"]:
                    cit.update(level="WARNING", status_message="uncited sentences or invalid [n]")
            t3 = time.perf_counter()

            root.update(
                output=cites["answer"],
                metadata={"no_answer": cites["no_answer"], "model": out["model"]},
            )
            trace_id = langfuse.get_current_trace_id()

        return {
            "question": question,
            **cites,                                   # includes the normalised "answer"
            "retrieved": [c["chunk_id"] for c in chunks],
            "model": out["model"],
            "tokens": {"prompt": out["prompt_tokens"], "completion": out["completion_tokens"]},
            "latency_ms": {
                "retrieve": round((t1 - t0) * 1000),
                "generate": round((t2 - t1) * 1000),
                "cite": round((t3 - t2) * 1000),
                "total": round((t3 - t0) * 1000),
            },
            "trace_id": trace_id,                      # lets eval scripts attach scores later
        }

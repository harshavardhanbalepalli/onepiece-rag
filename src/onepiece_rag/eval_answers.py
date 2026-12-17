"""Answer-quality eval (Day 5, ADR 008).

    uv run python -m onepiece_rag.eval_answers run            # ask every eval question, save results
    uv run python -m onepiece_rag.eval_answers grade <run_id> # YOU mark each answer -> Langfuse score

Each run is one Langfuse *session* (session_id = run_id) tagged "eval", so all its traces sit together.
Scores are attached to each trace by trace_id: "correctness-human" now, "correctness-judge" next.
Results are also saved to data/eval_runs/<run_id>.jsonl so grading doesn't need the network.
"""

import json
import sys
import time
from datetime import datetime
from pathlib import Path

from onepiece_rag.tracing import langfuse, propagate_attributes

QUESTIONS_FILE = Path("eval/questions.jsonl")
RUNS_DIR = Path("data/eval_runs")
PAUSE_S = 15  # Groq free tier: ~1,800 tokens per question -> about 4 questions/minute without 429s


def run() -> str:
    from onepiece_rag.generate.rag import RAG  # heavy import: only when actually running

    questions = [json.loads(line) for line in QUESTIONS_FILE.open(encoding="utf-8")]
    run_id = "eval-" + datetime.now().strftime("%Y%m%d-%H%M")
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RUNS_DIR / f"{run_id}.jsonl"
    rag = RAG()
    with out_path.open("w", encoding="utf-8") as out:
        for i, q in enumerate(questions):
            if i:
                time.sleep(PAUSE_S)
            with propagate_attributes(session_id=run_id, tags=["eval"],
                                      metadata={"question_id": str(q["id"])}):
                r = rag.ask(q["question"])
            row = {"id": q["id"], "question": q["question"], "expected": q.get("answer"),
                   "page": q.get("page"), "answer": r["answer"], "no_answer": r["no_answer"],
                   "citations": r["citations"], "retrieved": r["retrieved"],
                   "trace_id": r["trace_id"], "latency_ms": r["latency_ms"]["total"]}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"Q{q['id']:>2} {r['latency_ms']['total']:>6} ms  {r['answer'][:90]}")
    langfuse.flush()
    print(f"\nsaved {out_path}  ·  Langfuse session: {run_id}")
    return run_id


def grade(run_id: str) -> None:
    """Interactive: run this yourself in a terminal. 1 = correct, 0 = wrong, s = skip."""
    rows = [json.loads(line) for line in (RUNS_DIR / f"{run_id}.jsonl").open(encoding="utf-8")]
    for row in rows:
        print(f"\nQ{row['id']}: {row['question']}\n  expected: {row['expected']}\n  answer:   {row['answer']}")
        mark = input("  correct? [1/0/s] ").strip().lower()
        if mark not in ("1", "0"):
            continue
        note = input("  note (optional): ").strip() or None
        langfuse.create_score(trace_id=row["trace_id"], name="correctness-human",
                              score_id=f"{row['trace_id']}-correctness-human",  # fixed id: re-grading overwrites
                              value=float(mark), data_type="NUMERIC", comment=note)
    langfuse.flush()
    print("\nscores sent to Langfuse")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    run() if cmd == "run" else grade(sys.argv[2])

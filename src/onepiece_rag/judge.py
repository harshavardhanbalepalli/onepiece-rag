"""LLM-as-judge for answer correctness, calibrated against human grades (ADR 008).

    uv run python -m onepiece_rag.judge <run_id>

For each answer in data/eval_runs/<run_id>.jsonl: ask the judge model to compare it with the human-written
reference, attach the verdict to the answer's trace as score "correctness-judge", then report how often the
judge agrees with "human" (your grades). High agreement -> trust the judge on future runs; low -> fix the rubric.
"""

import json
import re
import sys
import time
from pathlib import Path

from onepiece_rag.eval_answers import QUESTIONS_FILE, RUNS_DIR
from onepiece_rag.generate.llm import LLM
from onepiece_rag.tracing import langfuse, propagate_attributes

RUBRIC_FILE = Path("eval/judge_rubric.md")  # the judge's instructions; edit this, not the code
JUDGE_SYSTEM = RUBRIC_FILE.read_text(encoding="utf-8")

PAUSE_S = 5


def judge_one(llm: LLM, question: str, reference: str, answer: str) -> dict:
    user = f"QUESTION: {question}\nREFERENCE: {reference}\nANSWER: {answer}"
    text = llm.complete(JUDGE_SYSTEM, user, name="judge-correctness")["text"]
    match = re.search(r"\{.*\}", text, re.S)  # tolerate stray text around the JSON
    verdict = json.loads(match.group(0)) if match else {}
    if verdict.get("correct") not in (0, 1):
        return {"reasoning": f"unparseable judge output: {text[:200]}", "correct": None}
    return verdict


def main(run_id: str) -> None:
    refs = {q["id"]: q["reference"] for q in map(json.loads, QUESTIONS_FILE.open(encoding="utf-8"))}
    rows = [json.loads(line) for line in (RUNS_DIR / f"{run_id}.jsonl").open(encoding="utf-8")]
    llm = LLM()
    agree, disagreements = 0, []
    for i, row in enumerate(rows):
        if i:
            time.sleep(PAUSE_S)
        with propagate_attributes(session_id=f"{run_id}-judge", tags=["judge"],
                                  metadata={"question_id": str(row["id"]), "judged_trace": row["trace_id"]}):
            v = judge_one(llm, row["question"], refs[row["id"]], row["answer"])
        if v["correct"] is not None:
            langfuse.create_score(trace_id=row["trace_id"], name="correctness-judge",
                                  score_id=f"{row['trace_id']}-correctness-judge",  # fixed id: re-runs overwrite
                                  value=float(v["correct"]), data_type="NUMERIC", comment=v["reasoning"])
        row["judge"] = v["correct"]
        same = v["correct"] == row.get("human")
        agree += same
        if not same:
            disagreements.append((row["id"], row.get("human"), v["correct"], v["reasoning"]))
        print(f"Q{row['id']:>2} human={row.get('human')} judge={v['correct']}  {'' if same else '<-- DISAGREE'}")
    langfuse.flush()
    with (RUNS_DIR / f"{run_id}.jsonl").open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"\nagreement: {agree}/{len(rows)} = {agree / len(rows):.0%}")
    for qid, h, j, why in disagreements:
        print(f"  Q{qid}: human={h} judge={j}  judge said: {why}")


if __name__ == "__main__":
    main(sys.argv[1])

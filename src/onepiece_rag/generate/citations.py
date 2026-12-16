"""Citation logic (ADR 007). Pair-written; spec = tests/test_citations.py.

The LLM writes "[2]"; we turn that into a real, clickable source AND check the model
followed the rules. Three checks:
  - valid      : [n] refers to a source that exists (1..k). [7] with 5 sources = made up.
  - unsupported: a factual sentence with NO citation -> possibly the model's own knowledge.
  - no_answer  : the model said the sources don't contain the information.
"""

import re

CITE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")          # [1]  [2][3]  [1, 4]
# gpt-oss ignores our "[n]" instruction and writes its trained style: 【2】 or 【1†L1-L4】
_MODEL_CITE = re.compile(r"【(\d+)(?:†[^】]*)?】")


def normalize_citations(text: str) -> str:
    """Rewrite the model's 【n†...】 citations to our [n] format. Never trust output format."""
    return _MODEL_CITE.sub(r"[\1]", text)
NO_ANSWER = re.compile(r"sources (?:don't|do not) (?:contain|cover|say|mention)", re.I)
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'])")


def cited_numbers(text: str) -> list[int]:
    nums: list[int] = []
    for group in CITE.findall(text):
        nums += [int(n) for n in group.split(",")]
    return nums


def extract_citations(answer: str, chunks: list[dict]) -> dict:
    answer = normalize_citations(answer)
    used = sorted(set(cited_numbers(answer)))
    valid = [n for n in used if 1 <= n <= len(chunks)]
    invalid = [n for n in used if n not in valid]

    unsupported = [
        s for s in _SENTENCE.split(answer.strip())
        if s and not CITE.search(s) and not NO_ANSWER.search(s)
    ]

    citations = [
        {
            "n": n,
            "page_title": chunks[n - 1]["page_title"],
            "section_path": chunks[n - 1]["section_path"],
            "url": chunks[n - 1]["url"],
            "chunk_id": chunks[n - 1]["chunk_id"],
        }
        for n in valid
    ]
    return {
        "answer": answer,
        "citations": citations,
        "invalid_citations": invalid,
        "unsupported_sentences": unsupported,
        "no_answer": bool(NO_ANSWER.search(answer)),
    }

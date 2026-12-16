"""Chunking strategies (ADR 004). Pair-written; spec = tests/test_chunker.py.

Run:  uv run pytest -v
"""

import re

MAX_CHARS = 1800      # stay below the embedding model's ~2,000-char (~512-token) limit
OVERLAP_CHARS = 200   # carried over as WHOLE sentences, up to this many chars
MIN_TAIL_CHARS = 300  # a split's leftover tail shorter than this merges into the previous chunk

# Step 1: every place that LOOKS like a sentence end: . ! ? (maybe + closing quote) then space.
_CANDIDATE_END = re.compile(r'(?<=[.!?])\s+|(?<=[.!?]["\')\]])\s+')
# Step 2: candidates that are NOT real ends: a single capital initial ("Monkey D.")
# or a common abbreviation ("Dr. Hogback", "Mt. Colubo").
_FALSE_END = re.compile(r'(?:\b[A-Z]|\b(?:Dr|Mr|Mrs|Ms|Mt|St|Jr|Sr|vs))\.$')


def split_sentences(text: str) -> list[str]:
    sentences: list[str] = []
    for part in _CANDIDATE_END.split(text):
        if sentences and _FALSE_END.search(sentences[-1]):
            sentences[-1] += " " + part      # glue back: the previous cut was a false end
        elif part:
            sentences.append(part)
    return sentences


def _split_words(text: str, max_chars: int) -> list[str]:
    """Last resort: pack whole words into pieces <= max_chars."""
    pieces, current = [], ""
    for word in text.split():
        if current and len(current) + 1 + len(word) > max_chars:
            pieces.append(current)
            current = word
        else:
            current = f"{current} {word}" if current else word
    if current:
        pieces.append(current)
    return pieces


def _break_down(text: str, max_chars: int) -> list[str]:
    """PHASE 1: section -> pieces, each <= max_chars, using the strongest boundary that works:
    paragraph, then sentence, then word."""
    pieces: list[str] = []
    for para in text.split("\n"):
        para = para.strip()
        if not para:
            continue
        if len(para) <= max_chars:
            pieces.append(para)
            continue
        for sent in split_sentences(para):
            if len(sent) <= max_chars:
                pieces.append(sent)
            else:
                pieces.extend(_split_words(sent, max_chars))
    return pieces


def fixed_size_chunks(text: str, size: int = MAX_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    """Baseline strategy: cut every `size` chars, each window starting `size - overlap`
    after the previous one. Ignores sentences and structure on purpose; we compare it
    against the hybrid chunker."""
    step = size - overlap
    chunks = []
    for start in range(0, len(text), step):
        chunks.append(text[start:start + size])
        if start + size >= len(text):   # this window already reached the end
            break
    return chunks


def chunk_text(
    text: str,
    max_chars: int = MAX_CHARS,
    overlap_chars: int = OVERLAP_CHARS,
    min_tail_chars: int = MIN_TAIL_CHARS,
) -> list[str]:
    """Hybrid strategy for ONE section's text.

    - fits in max_chars  -> [text] unchanged (even if tiny: short sections are complete facts)
    - too big            -> pack paragraphs; a paragraph that's still too big -> pack sentences;
                            a sentence that's still too big -> pack words
    - overlap            -> each new chunk starts with the last whole sentence(s) of the previous
                            chunk, up to overlap_chars
    - leftover tail      -> if the last chunk is shorter than min_tail_chars, merge it into the
                            previous one
    """
    if len(text) <= max_chars:
        return [text]

    # PHASE 2: greedily pack pieces into chunks.
    chunks: list[str] = []
    overlaps: list[str] = [""]          # overlaps[i] = text chunk i starts with, copied from chunk i-1
    current = ""
    for piece in _break_down(text, max_chars):
        candidate = f"{current}\n{piece}" if current else piece
        if len(candidate) <= max_chars:
            current = candidate          # still fits: keep filling
            continue
        chunks.append(current)           # full: close it ...
        overlap = _overlap_tail(current, overlap_chars)
        current = f"{overlap}\n{piece}" if overlap else piece   # ... and start the next one
        if len(current) > max_chars:     # overlap + piece won't fit: drop the overlap
            current, overlap = piece, ""
        overlaps.append(overlap)
    chunks.append(current)

    # Leftover tail too short to stand alone: merge its NEW text into the previous chunk.
    if len(chunks) > 1 and len(chunks[-1]) < min_tail_chars:
        new_text = chunks[-1][len(overlaps[-1]):].lstrip("\n")
        chunks[-2] = f"{chunks[-2]}\n{new_text}"
        chunks.pop()
    return chunks


def _overlap_tail(chunk: str, overlap_chars: int) -> str:
    """The last WHOLE sentences of `chunk`, totalling at most overlap_chars."""
    tail: list[str] = []
    size = 0
    for sent in reversed(split_sentences(chunk.replace("\n", " "))):
        size += len(sent) + (1 if tail else 0)
        if size > overlap_chars:
            break
        tail.insert(0, sent)
    return " ".join(tail)


def chunk_page(page: dict) -> list[dict]:
    """Turn one processed page (data/processed/*.json) into chunk records.

    Each record: {"chunk_id", "page_title", "url", "section_path", "chunk_index",
                  "n_chunks", "text"}
    chunk_id must be deterministic (same input -> same id), so re-indexing is idempotent.
    """
    records = []
    for section in page["sections"]:
        pieces = chunk_text(section["text"])
        for i, text in enumerate(pieces):
            records.append({
                # readable + stable: built from the chunk's address, not a counter or uuid
                "chunk_id": f"{page['title']}::{section['path']}::{i}",
                "page_title": page["title"],
                "url": page["url"],
                "section_path": section["path"],
                "chunk_index": i,
                "n_chunks": len(pieces),
                "text": text,
            })
    return records

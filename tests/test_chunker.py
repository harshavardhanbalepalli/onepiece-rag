"""Spec for the chunker. All tests must pass. Read each test name: it's a requirement."""

import re

from onepiece_rag.chunking.chunker import chunk_page, chunk_text, fixed_size_chunks

MAX, OVERLAP, MIN_TAIL = 1800, 200, 300


def make_text(n_paragraphs: int, sentences_per_para: int = 6) -> str:
    """Synthetic section: numbered sentences so we can track every one."""
    paras = []
    for p in range(n_paragraphs):
        sents = [f"Sentence {p}-{s} describes Zoro training hard on the island." for s in range(sentences_per_para)]
        paras.append(" ".join(sents))
    return "\n".join(paras)


def sentences_of(text: str) -> list[str]:
    return re.findall(r"Sentence \d+-\d+[^.]*\.", text)


# ---------- fixed-size baseline ----------

def test_fixed_size_windows_have_requested_size_and_overlap():
    text = "x" * 5000
    chunks = fixed_size_chunks(text, size=1000, overlap=200)
    assert all(len(c) <= 1000 for c in chunks)
    assert chunks[0][-200:] == chunks[1][:200]          # consecutive windows share `overlap` chars
    assert "".join(c[200:] if i else c for i, c in enumerate(chunks)) == text  # nothing lost


# ---------- hybrid: small sections ----------

def test_section_that_fits_is_one_unchanged_chunk():
    text = make_text(2, 3)
    assert len(text) <= MAX
    assert chunk_text(text) == [text]


def test_tiny_section_is_kept_not_dropped():
    text = "Brook has a little brother."
    assert chunk_text(text) == [text]


# ---------- hybrid: big sections ----------

def test_big_section_is_split_and_respects_max():
    text = make_text(10)
    chunks = chunk_text(text)
    assert len(chunks) > 1
    # a merged leftover tail may push the last chunk slightly over MAX
    assert all(len(c) <= MAX + MIN_TAIL for c in chunks)
    assert all(len(c) <= MAX for c in chunks[:-1])


def test_no_sentence_is_lost():
    text = make_text(10)
    joined = " ".join(chunk_text(text))
    for s in sentences_of(text):
        assert s in joined, f"lost: {s}"


def test_chunks_contain_only_whole_sentences():
    for c in chunk_text(make_text(10)):
        c = c.strip()
        assert c.startswith("Sentence"), f"starts mid-sentence: {c[:40]!r}"
        assert c.endswith("."), f"ends mid-sentence: {c[-40:]!r}"


def test_next_chunk_starts_with_overlap_from_previous():
    chunks = chunk_text(make_text(10))
    for prev, nxt in zip(chunks, chunks[1:]):
        prev_s, next_s = sentences_of(prev), sentences_of(nxt)
        k = 0
        while k < len(next_s) and next_s[k] in prev_s:
            k += 1
        assert k >= 1, "overlap missing: next chunk should start by repeating prev's last sentence(s)"
        assert next_s[:k] == prev_s[-k:], "overlap must be the TAIL of the previous chunk, in order"


def test_overlap_is_bounded():
    chunks = chunk_text(make_text(10))
    for prev, nxt in zip(chunks, chunks[1:]):
        shared = [s for s in sentences_of(nxt) if s in sentences_of(prev)]
        assert len(" ".join(shared)) <= OVERLAP, "overlap longer than OVERLAP_CHARS"


def test_short_leftover_tail_is_merged():
    chunks = chunk_text(make_text(10))
    assert len(chunks[-1]) >= MIN_TAIL


def test_paragraph_without_punctuation_falls_back_to_words():
    text = " ".join(["Gomu"] * 1000)   # 4,999 chars, no sentence boundary at all
    chunks = chunk_text(text)
    assert all(len(c) <= MAX + MIN_TAIL for c in chunks)
    assert all(not c.startswith("omu") and not c.endswith("Gom") for c in chunks), "cut mid-word"


def test_names_with_initials_are_not_split_as_sentences():
    # "Monkey D. Luffy" contains ". " -- a naive sentence splitter breaks here.
    sent = "Monkey D. Luffy met Portgas D. Ace and Monkey D. Garp on Dawn Island. "
    chunks = chunk_text(sent * 60)
    assert all(not c.lstrip().startswith(("Luffy", "Ace", "Garp")) for c in chunks), \
        "a chunk starts right after an initial like 'D.' -- your sentence splitter is too naive"


# ---------- page -> chunk records ----------

PAGE = {
    "title": "Brook/Personality and Relationships",
    "url": "https://onepiece.fandom.com/wiki/Brook/Personality_and_Relationships",
    "sections": [
        {"heading": "Family", "path": "Relationships > Family", "text": "Brook has a little brother."},
        {"heading": "Long", "path": "Personality > Long", "text": make_text(10)},
    ],
}


def test_chunk_records_carry_citation_metadata():
    records = chunk_page(PAGE)
    first = records[0]
    assert first["page_title"] == PAGE["title"]
    assert first["url"] == PAGE["url"]
    assert first["section_path"] == "Relationships > Family"
    assert (first["chunk_index"], first["n_chunks"]) == (0, 1)
    long_chunks = [r for r in records if r["section_path"] == "Personality > Long"]
    assert [r["chunk_index"] for r in long_chunks] == list(range(len(long_chunks)))
    assert all(r["n_chunks"] == len(long_chunks) for r in long_chunks)


def test_chunk_ids_are_unique_and_deterministic():
    a, b = chunk_page(PAGE), chunk_page(PAGE)
    ids = [r["chunk_id"] for r in a]
    assert len(ids) == len(set(ids)), "duplicate chunk_id"
    assert ids == [r["chunk_id"] for r in b], "chunk_id changes between runs -> re-indexing won't be idempotent"

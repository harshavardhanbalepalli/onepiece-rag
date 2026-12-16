from onepiece_rag.generate.citations import cited_numbers, extract_citations

CHUNKS = [
    {"page_title": f"Page{i}", "section_path": f"Sec{i}", "url": f"u{i}", "chunk_id": f"c{i}"}
    for i in range(1, 4)
]


def test_parses_all_citation_styles():
    assert cited_numbers("A [1]. B [2][3]. C [1, 3].") == [1, 2, 3, 1, 3]


def test_normalises_model_native_citation_style():
    out = extract_citations("Shanks gave it【2】. He swore【1†L1-L4】【3】.", CHUNKS)
    assert out["answer"] == "Shanks gave it[2]. He swore[1][3]."
    assert [c["n"] for c in out["citations"]] == [1, 2, 3]
    assert out["unsupported_sentences"] == []


def test_maps_numbers_to_sources_once_each():
    out = extract_citations("Shanks gave it [2]. He promised [2].", CHUNKS)
    assert [c["n"] for c in out["citations"]] == [2]
    assert out["citations"][0]["url"] == "u2"


def test_flags_made_up_source_numbers():
    assert extract_citations("Fact [7].", CHUNKS)["invalid_citations"] == [7]


def test_flags_uncited_sentences():
    out = extract_citations("Shanks gave it [1]. Luffy wants to be Pirate King.", CHUNKS)
    assert out["unsupported_sentences"] == ["Luffy wants to be Pirate King."]


def test_detects_no_answer_and_does_not_flag_it():
    out = extract_citations("The sources don't contain this information.", CHUNKS)
    assert out["no_answer"] is True
    assert out["unsupported_sentences"] == []

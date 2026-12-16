"""Spec for BM25: the 4-chunk dry run from the lesson, as tests."""

from onepiece_rag.search.bm25 import BM25, tokenize

DOCS = [
    {"chunk_id": "c1", "text": "Luffy is captain of the Straw Hat crew. Luffy loves meat."},
    {"chunk_id": "c2", "text": "Nami joined the crew as navigator. Nami loves tangerines."},
    {"chunk_id": "c3", "text": "Arlong ruled Cocoyasi village. Nami worked for Arlong to save the village."},
    {"chunk_id": "c4", "text": "The crew sailed to the Grand Line on the crew's ship."},
]
QUERY = "Why did Nami join Arlong's crew?"


def test_tokenize_lowercases_drops_punctuation_and_question_words():
    assert tokenize(QUERY) == ["nami", "join", "arlong", "crew"]


def test_tokenize_folds_accents():
    assert tokenize("Bell-mère") == ["bell", "mere"]


def test_index_counts_term_frequency_per_chunk():
    bm = BM25(DOCS)
    assert bm.index["nami"] == {"c2": 2, "c3": 1}
    assert bm.index["crew"] == {"c1": 1, "c2": 1, "c4": 2}


def test_rare_words_are_worth_more():
    bm = BM25(DOCS)
    assert bm.idf("arlong") > bm.idf("nami") > bm.idf("crew") > 0


def test_dry_run_ranking():
    ranked = [h["chunk_id"] for h in BM25(DOCS).search(QUERY, k=4)]
    assert ranked == ["c3", "c2", "c4", "c1"]


def test_repeats_have_diminishing_returns():
    once = BM25([{"chunk_id": "a", "text": "arlong x x x x"}, {"chunk_id": "z", "text": "y"}])
    twice = BM25([{"chunk_id": "a", "text": "arlong arlong x x x"}, {"chunk_id": "z", "text": "y"}])
    s1, s2 = once.search("arlong")[0]["score"], twice.search("arlong")[0]["score"]
    assert s1 < s2 < 2 * s1


def test_unknown_words_score_nothing():
    assert BM25(DOCS).search("gomu gomu") == []

from onepiece_rag.search.hybrid import rrf


def test_rrf_dry_run_from_lesson():
    vector = ["A", "B", "x3", "x4", "x5", "C"]          # A=1, B=2, C=6
    bm25 = ["C", "D", "y3", "y4", "y5", "y6", "y7", "A"]  # C=1, D=2, A=8
    ranked = [cid for cid, _ in rrf([vector, bm25])]
    assert ranked[:2] == ["C", "A"]                     # liked by BOTH lists
    assert set(ranked[2:4]) == {"B", "D"}               # #2 in only one list


def test_agreement_beats_single_first_place():
    fused = dict(rrf([["solo", "both"], ["x", "both"]]))
    assert fused["both"] > fused["solo"]

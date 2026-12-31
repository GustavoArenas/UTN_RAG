import pytest

from jarvis.contracts import ChildHit
from jarvis.retrieval.exact import find_exact_matches, query_identifiers
from jarvis.retrieval.fusion import expand_to_parents, rrf_fuse
from jarvis.retrieval.lexical import LexicalIndex, tokenize

from .fakes import make_corpus


def _hit(cid, pid, rank, method="dense"):
    return ChildHit(child_id=cid, parent_id=pid, rank=rank, score=1.0 / rank, retrieval_method=method)


# --- tokenizador ------------------------------------------------------------------------------
def test_tokenizer_keeps_full_identifier_and_bare_name():
    toks = tokenize("Use AT+QMTOPEN para abrir")
    assert "at+qmtopen" in toks and "qmtopen" in toks
    assert "at" not in toks  # el prefijo suelto no se emite


def test_tokenizer_keeps_command_forms_and_urc():
    assert {"at+qmtopen=?", "at+qmtopen"} <= set(tokenize("AT+QMTOPEN=?"))
    assert {"at+qmtopen?", "at+qmtopen"} <= set(tokenize("AT+QMTOPEN?"))
    assert "qmtopen" in tokenize("+QMTOPEN: 0,0")


def test_tokenizer_does_not_reduce_model_names_to_prefixes():
    toks = tokenize("BC660K-GL y BC950K-GL")
    assert "bc660k-gl" in toks and "bc950k-gl" in toks
    assert "bc660k" not in toks


def test_tokenizer_splits_snake_case_without_digits_and_is_deterministic():
    toks = tokenize("<TCP_connectID>")
    assert {"tcp_connectid", "tcp", "connectid"} <= set(toks)
    assert tokenize("AT+QMTCFG=\"keepalive\"") == tokenize("AT+QMTCFG=\"keepalive\"")


# --- BM25 -------------------------------------------------------------------------------------
def test_bm25_finds_exact_identifier_and_ranks_definition_first():
    _, children = make_corpus()
    hits = LexicalIndex(children, k1=1.5, b=0.75).search("AT+QMTOPEN", 5)
    assert hits[0].parent_id == "p-open"
    assert {h.parent_id for h in hits} >= {"p-open", "p-conn"}
    assert [h.rank for h in hits] == list(range(1, len(hits) + 1))
    assert all(h.retrieval_method == "lexical" for h in hits)


def test_bm25_returns_nothing_without_a_real_match():
    _, children = make_corpus()
    assert LexicalIndex(children, k1=1.5, b=0.75).search("zzzxqy inexistente", 5) == []
    assert LexicalIndex(children, k1=1.5, b=0.75).search("", 5) == []


def test_bm25_respects_allowed_set_and_validates_input():
    _, children = make_corpus()
    index = LexicalIndex(children, k1=1.5, b=0.75)
    assert [h.child_id for h in index.search("AT+QMTOPEN", 5, allowed={"p-conn:c0"})] == ["p-conn:c0"]
    with pytest.raises(ValueError):
        index.search("x", 0)
    with pytest.raises(ValueError):
        LexicalIndex([], k1=1.5, b=0.75)


# --- RRF --------------------------------------------------------------------------------------
def test_rrf_matches_formula_and_rewards_agreement():
    dense = [_hit("a", "pa", 1), _hit("b", "pb", 2)]
    lexical = [_hit("b", "pb", 1, "lexical"), _hit("c", "pc", 2, "lexical")]
    fused = rrf_fuse([dense, lexical], rrf_constant=60)
    scores = {h.child_id: h.score for h in fused}
    assert scores["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert scores["a"] == pytest.approx(1 / 61)
    assert [h.child_id for h in fused] == ["b", "a", "c"]
    assert [h.rank for h in fused] == [1, 2, 3] and all(h.retrieval_method == "fused" for h in fused)


def test_rrf_ties_break_by_child_id_and_duplicates_count_once():
    fused = rrf_fuse([[_hit("z", "pz", 1)], [_hit("a", "pa", 1)]], rrf_constant=60)
    assert [h.child_id for h in fused] == ["a", "z"]
    dup = rrf_fuse([[_hit("a", "pa", 1), _hit("a", "pa", 2)]], rrf_constant=60)
    assert dup[0].score == pytest.approx(1 / 61)
    assert rrf_fuse([[], []], rrf_constant=60) == []
    with pytest.raises(ValueError):
        rrf_fuse([[]], rrf_constant=0)


def test_expand_to_parents_dedupes_and_orders_by_best_child():
    fused = rrf_fuse([[_hit("c1", "P1", 1), _hit("c2", "P2", 2), _hit("c3", "P1", 3), _hit("c4", "P3", 4)]], 60)
    parents = expand_to_parents(fused, limit=2)
    assert [p.parent_id for p in parents] == ["P1", "P2"]
    assert parents[0].matched_child_ids == ["c1", "c3"]
    assert [p.fused_rank for p in parents] == [1, 2]
    assert expand_to_parents([], limit=3) == []


# --- identificadores exactos ------------------------------------------------------------------
def test_query_identifiers_normalizes_case_and_dedupes():
    assert query_identifiers("¿Qué hace at+qmtopen? ¿y AT+QMTOPEN o AT+QMTCONN?") == ["AT+QMTOPEN", "AT+QMTCONN"]
    assert query_identifiers("sin comandos") == []


def test_exact_matches_label_definition_vs_mention_and_respect_word_boundary():
    _, children = make_corpus()
    matches = find_exact_matches(["AT+QMTOPEN"], children)
    kinds = {m.parent_id: m.kind for m in matches}
    assert kinds == {"p-open": "definition", "p-conn": "mention"}
    assert matches[0].kind == "definition"  # las definiciones van primero
    assert find_exact_matches(["AT+QMTOPE"], children) == []  # un prefijo no es coincidencia exacta

import numpy as np
import pytest

from jarvis.contracts import QueryFilters, QueryRequest, Retriever
from jarvis.retrieval.dense import DenseIndex, EmbeddingError, build_embedding_text, normalize_vector
from jarvis.retrieval.hybrid import HybridRetriever
from jarvis.retrieval.lexical import LexicalIndex, UnsupportedFilterError
from jarvis.retrieval.rerank import RerankError, apply_rerank

from .fakes import CFG, DIM, HashingEmbedder, KeywordReranker, make_corpus, make_store

EMB = HashingEmbedder()


def _retriever(*, dense=True, reranker=None, cfg=CFG):
    parents, children = make_corpus()
    index = DenseIndex.build(children, EMB, DIM, batch_size=2) if dense else None
    return HybridRetriever(
        store=make_store(parents, children), children=children,
        lexical=LexicalIndex(children, k1=cfg.bm25_k1, b=cfg.bm25_b), cfg=cfg,
        index_version="test-1", dense=index, embedder=EMB if dense else None, reranker=reranker,
    )


def _req(q, **filters):
    return QueryRequest(query=q, request_id="r1", filters=QueryFilters(**filters))


# --- vectores / índice denso ------------------------------------------------------------------
def test_normalize_vector_validates_dimension_finiteness_and_norm():
    assert np.linalg.norm(normalize_vector([3, 4], 2)) == pytest.approx(1.0)
    for bad in ([1, 2, 3], [0, 0], [float("nan"), 1], [float("inf"), 1]):
        with pytest.raises(EmbeddingError):
            normalize_vector(bad, 2)


def test_dense_search_is_cosine_ordered_with_stable_ties():
    _, children = make_corpus()
    index = DenseIndex.build(children, EMB, DIM, batch_size=3)
    hits = index.search(EMB.embed_query("modo de ahorro de energia PSM"), 4)
    assert hits[0].parent_id == "p-psm"
    assert all(h.retrieval_method == "dense" for h in hits)
    assert [h.rank for h in hits] == [1, 2, 3, 4]
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)


def test_dense_build_rejects_wrong_vector_count_and_roundtrips(tmp_path):
    _, children = make_corpus()

    class Short(HashingEmbedder):
        def embed_documents(self, texts):
            return super().embed_documents(texts)[:-1]

    with pytest.raises(EmbeddingError):
        DenseIndex.build(children, Short(), DIM, batch_size=10)
    index = DenseIndex.build(children, EMB, DIM, batch_size=10)
    index.save(tmp_path / "v.npz")
    q = EMB.embed_query("AT+QMTOPEN")
    assert DenseIndex.load(tmp_path / "v.npz").search(q, 3) == index.search(q, 3)


def test_index_from_another_embedding_space_is_rejected_on_load(tmp_path):
    from jarvis.retrieval.local_embedder import embedding_fingerprint

    _, children = make_corpus()
    fp = embedding_fingerprint("p", "modelo-a", DIM)
    DenseIndex.build(children, EMB, DIM, 4, fingerprint=fp).save(tmp_path / "i.npz")
    assert DenseIndex.load(tmp_path / "i.npz", expected_fingerprint=fp).fingerprint == fp
    with pytest.raises(EmbeddingError):
        DenseIndex.load(tmp_path / "i.npz", expected_fingerprint=embedding_fingerprint("p", "modelo-b", DIM))
    DenseIndex.build(children, EMB, DIM, 4).save(tmp_path / "sin.npz")  # sin huella declarada
    with pytest.raises(EmbeddingError):
        DenseIndex.load(tmp_path / "sin.npz", expected_fingerprint=fp)


def test_fingerprint_depends_on_every_part_of_the_configuration():
    from jarvis.retrieval.local_embedder import embedding_fingerprint as f

    base = f("p", "m", 768)
    assert base == f("p", "m", 768)
    assert len({base, f("q", "m", 768), f("p", "n", 768), f("p", "m", 1024), f("p", "m", 768, False)}) == 5


def test_embedding_text_has_deterministic_header_and_keeps_literal_child_text():
    _, children = make_corpus()
    text = build_embedding_text(children[0])
    assert text.startswith("Manual sintetico v1.2 | 3.3.2 AT+QMTOPEN")
    assert text.endswith(children[0].text)


# --- retriever --------------------------------------------------------------------------------
def test_retriever_satisfies_contract_and_returns_full_selected_parents():
    r = _retriever()
    assert isinstance(r, object) and hasattr(r, "retrieve")
    result = r.retrieve(_req("AT+QMTOPEN"))
    assert result.index_version == "test-1"
    assert len(result.selected_parents) == len(result.selected_parent_ids) <= CFG.max_parents
    assert [p.parent_id for p in result.selected_parents] == result.selected_parent_ids
    assert len(set(result.selected_parent_ids)) == len(result.selected_parent_ids)
    assert result.ranked_dense and result.ranked_lexical and result.ranked_fused
    assert set(result.timings) == {"dense_ms", "lexical_ms", "rerank_ms"}


def test_retriever_without_dense_runs_lexical_only_and_says_so():
    result = _retriever(dense=False).retrieve(_req("AT+QMTOPEN"))
    assert result.ranked_dense == [] and result.ranked_lexical != []
    assert result.selected_parent_ids[0] == "p-open"


def test_rerank_puts_requested_parent_first_and_records_scores():
    result = _retriever(reranker=KeywordReranker()).retrieve(_req("ahorro de energia PSM temporizadores"))
    assert result.selected_parent_ids[0] == "p-psm"
    assert result.ranked_parents[0].rerank_score is not None
    assert [h.rank for h in result.ranked_parents] == list(range(1, len(result.ranked_parents) + 1))


def test_exact_rescue_adds_the_defining_parent_and_is_reported_separately():
    parents, children = make_corpus()

    class DenseLeavesItBehind(DenseIndex):  # el denso deja atrás el padre que define el comando
        def search(self, query_vector, top_k, allowed=None):
            return [h for h in super().search(query_vector, top_k, allowed) if h.parent_id != "p-open"]

    class LexicalLeavesItBehind(LexicalIndex):  # y la vía léxica tampoco lo trae
        def search(self, query, top_k, allowed=None):
            return [h for h in super().search(query, top_k, allowed) if h.parent_id != "p-open"]

    r = HybridRetriever(
        store=make_store(parents, children), children=children,
        lexical=LexicalLeavesItBehind(children, k1=1.5, b=0.75), cfg=CFG, index_version="t",
        dense=DenseLeavesItBehind.build(children, EMB, DIM, 4), embedder=EMB,
    )
    trace = r.retrieve_with_trace(_req("AT+QMTOPEN"))
    assert trace.identifiers == ["AT+QMTOPEN"]
    assert trace.rescued_parent_ids == ["p-open"]
    assert "p-open" in [h.parent_id for h in trace.result.ranked_parents]
    assert "p-open" not in [h.parent_id for h in trace.result.ranked_fused]  # no figura en el ranking híbrido


def test_exact_rescue_can_be_turned_off_to_measure_the_pure_hybrid():
    parents, children = make_corpus()

    class LexicalLeavesItBehind(LexicalIndex):
        def search(self, query, top_k, allowed=None):
            return [h for h in super().search(query, top_k, allowed) if h.parent_id != "p-open"]

    class DenseLeavesItBehind(DenseIndex):
        def search(self, query_vector, top_k, allowed=None):
            return [h for h in super().search(query_vector, top_k, allowed) if h.parent_id != "p-open"]

    def build(rescue):
        return HybridRetriever(
            store=make_store(parents, children), children=children,
            lexical=LexicalLeavesItBehind(children, k1=1.5, b=0.75), cfg=CFG, index_version="t",
            dense=DenseLeavesItBehind.build(children, EMB, DIM, 4), embedder=EMB, exact_rescue=rescue,
        )

    assert build(True).retrieve_with_trace(_req("AT+QMTOPEN")).rescued_parent_ids == ["p-open"]
    off = build(False).retrieve_with_trace(_req("AT+QMTOPEN"))
    assert off.rescued_parent_ids == []
    assert "p-open" not in [h.parent_id for h in off.result.ranked_parents]


def test_filters_version_empty_scope_and_unsupported_filters_are_not_silently_widened():
    r = _retriever()
    assert r.retrieve(_req("AT+QMTOPEN", version="1.2")).selected_parent_ids
    empty = r.retrieve(_req("AT+QMTOPEN", version="9.9"))
    assert empty.selected_parents == [] and empty.ranked_fused == []
    with pytest.raises(UnsupportedFilterError):
        r.retrieve(_req("AT+QMTOPEN", manufacturer="Quectel"))
    with pytest.raises(UnsupportedFilterError):
        r.retrieve(_req("AT+QMTOPEN", device_models=["BC660K-GL"]))


def test_no_match_gives_empty_lists_not_fake_values():
    result = _retriever(dense=False).retrieve(_req("zzzxqy inexistente"))
    assert result.ranked_lexical == [] and result.selected_parents == []


def test_rerank_count_mismatch_fails_loudly():
    parents, children = make_corpus()

    class Bad:
        def score(self, query, parents):
            return [1.0]

    from jarvis.retrieval.fusion import expand_to_parents, rrf_fuse
    from jarvis.contracts import ChildHit

    fused = rrf_fuse([[ChildHit(child_id="p-open:c0", parent_id="p-open", rank=1, score=1.0, retrieval_method="lexical"),
                       ChildHit(child_id="p-conn:c0", parent_id="p-conn", rank=2, score=0.5, retrieval_method="lexical")]], 60)
    with pytest.raises(RerankError):
        apply_rerank("q", expand_to_parents(fused, 5), {p.parent_id: p for p in parents}, Bad())


def test_dense_and_embedder_must_come_together():
    parents, children = make_corpus()
    with pytest.raises(ValueError):
        HybridRetriever(store=make_store(parents, children), children=children,
                        lexical=LexicalIndex(children, k1=1.5, b=0.75), cfg=CFG, index_version="t",
                        dense=DenseIndex.build(children, EMB, DIM, 4))

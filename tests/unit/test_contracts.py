import pytest
from pydantic import ValidationError

from jarvis.contracts import (
    AnswerResult,
    ChildHit,
    Parent,
    QueryRequest,
    RetrievalResult,
)


def make_parent(**kw):
    base = dict(
        parent_id="p1",
        document_id="d1",
        section="3.1",
        page_start=1,
        page_end=2,
        text="texto",
        version="1.0",
        token_count=10,
    )
    return Parent(**{**base, **kw})


def test_parent_requires_non_empty_id():
    with pytest.raises(ValidationError):
        make_parent(parent_id="")


def test_pages_start_at_one():
    with pytest.raises(ValidationError):
        make_parent(page_start=0)


def test_rank_starts_at_one():
    with pytest.raises(ValidationError):
        ChildHit(child_id="c1", parent_id="p1", rank=0, score=0.5, retrieval_method="dense")


def test_models_are_frozen_and_forbid_extra_fields():
    p = make_parent()
    with pytest.raises(ValidationError):
        p.text = "otro"
    with pytest.raises(ValidationError):
        make_parent(inventado="x")


def test_empty_retrieval_result_has_empty_lists_not_fake_values():
    r = RetrievalResult(index_version="snap-1")
    assert r.ranked_dense == [] and r.selected_parents == []


def test_answer_status_is_restricted():
    with pytest.raises(ValidationError):
        AnswerResult(status="quizas", answer="", request_id="r", trace_id="t")
    ok = AnswerResult(status="insufficient_evidence", answer="No figura.", request_id="r", trace_id="t")
    assert ok.citations == []


def test_query_request_roundtrip_json():
    q = QueryRequest(query="¿Qué hace AT+QMTOPEN?", request_id="r1")
    assert QueryRequest.model_validate_json(q.model_dump_json()) == q

import json

import pytest

from jarvis.contracts import Parent
from jarvis.retrieval.dev_eval import LabelError, build_report, load_dataset, render, resolve_relevant
from jarvis.settings import REPO_ROOT


def _p(pid, doc, section):
    return Parent(parent_id=pid, document_id=doc, section=section, text="t", version="1", token_count=1)


def test_resolve_matches_last_title_per_document_and_is_case_sensitive():
    parents = [
        _p("a", "d1", "9 Power > 9.3. AT+CFUN  Set UE Functionality"),
        _p("b", "d2", "9.3. AT+CFUN Otro manual"),
        _p("c", "d1", "3.1. ATE  Set Command Echo Mode"),
        _p("d", "d1", "12.1. AT+CSCA Update SMSC Address"),
    ]
    item = {"id": "x", "relevant": [{"document_id": "d1", "title_contains": "AT+CFUN"}]}
    assert resolve_relevant(item, parents) == {"a"}  # el otro manual no cuenta
    echo = {"id": "y", "relevant": [{"document_id": "d1", "title_contains": "ATE Set Command Echo"}]}
    assert resolve_relevant(echo, parents) == {"c"}  # "Update" no coincide con "ATE"


def test_unmatched_label_fails_loudly():
    with pytest.raises(LabelError):
        resolve_relevant({"id": "z", "relevant": [{"document_id": "d1", "title_contains": "NO EXISTE"}]}, [_p("a", "d1", "x")])


def test_real_dataset_is_well_formed():
    rows = load_dataset()
    assert len(rows) >= 20
    assert {r["split"] for r in rows} == {"dev", "test"}
    assert {r["language"] for r in rows} == {"es", "en"}
    for r in rows:
        assert r["question"].strip() and r["relevant"]
        assert all({"document_id", "title_contains"} <= set(label) for label in r["relevant"])


def test_real_dataset_labels_resolve_against_local_chunks_when_present():
    from jarvis.ingestion.chunk_store import FileChunkStore

    chunks = REPO_ROOT / "data" / "staging" / "chunks"
    if not chunks.is_dir():
        pytest.skip("No hay chunks locales")
    parents = FileChunkStore.from_directory(chunks).all_parents()
    for row in load_dataset():
        assert resolve_relevant(row, parents)


def test_report_is_deterministic_and_lists_misses(tmp_path):
    run = {"label": "base", "children": 10, "parents": 5, "chunks_dir": "c", "results": [
        {"id": "q1", "split": "dev", "language": "es", "question": "uno", "n_relevant": 1, "ranks": {"denso": 1, "bm25": None, "rrf": 1}},
        {"id": "q2", "split": "test", "language": "en", "question": "dos", "n_relevant": 1, "ranks": {"denso": 7, "bm25": None, "rrf": None}},
    ]}
    (tmp_path / "base.json").write_text(json.dumps(run), encoding="utf-8")
    out = tmp_path / "r.md"
    build_report(tmp_path, out)
    first = out.read_text(encoding="utf-8")
    build_report(tmp_path, out)
    assert out.read_text(encoding="utf-8") == first
    assert "`q2` (test, en): dos" in first and "`q1`" not in first.split("no entran al top 5")[1]
    assert "| base (10 hijos) | rrf | 1 | 1.00 | 1.00 | 1.00 |" in first  # solo q1 es dev

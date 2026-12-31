"""Integración sobre los chunks reales del piloto (data/staging/chunks, local y fuera de Git).

Se omite si esos datos no existen en la máquina. No usa red ni claves: solo la vía léxica.
Comprueba comportamiento general, no un resultado esperado prefabricado por consulta.
"""

from pathlib import Path

import pytest

from jarvis.contracts import QueryRequest
from jarvis.ingestion.chunk_store import FileChunkStore
from jarvis.retrieval.hybrid import HybridRetriever
from jarvis.retrieval.lexical import LexicalIndex
from jarvis.settings import REPO_ROOT, load_settings

CHUNKS = REPO_ROOT / "data" / "staging" / "chunks"
pytestmark = pytest.mark.skipif(
    not CHUNKS.is_dir() or not list(CHUNKS.glob("*.json")),
    reason="No hay chunks locales; ejecutar python -m jarvis.ingestion.chunking_report",
)


@pytest.fixture(scope="module")
def retriever():
    cfg = load_settings().retrieval
    store = FileChunkStore.from_directory(CHUNKS)
    children = store.all_children()
    return HybridRetriever(
        store=store, children=children,
        lexical=LexicalIndex(children, k1=cfg.bm25_k1, b=cfg.bm25_b),
        cfg=cfg, index_version="pilot-local",
    )


@pytest.mark.parametrize("command", ["AT+QMTOPEN", "AT+CPSMS", "AT+QMTCONN", "AT+CGDCONT", "AT+QCOAPSEND"])
def test_the_section_that_defines_a_command_is_among_the_selected_parents(retriever, command):
    result = retriever.retrieve(QueryRequest(query=f"¿Qué hace {command}?", request_id="r"))
    sections = [p.section.upper() for p in result.selected_parents]
    assert any(command in s for s in sections), (command, sections)


def test_results_are_reproducible(retriever):
    req = QueryRequest(query="AT+QMTOPEN", request_id="r")
    a, b = retriever.retrieve(req), retriever.retrieve(req)
    assert a.selected_parent_ids == b.selected_parent_ids
    assert [h.child_id for h in a.ranked_lexical] == [h.child_id for h in b.ranked_lexical]

import pytest

from jarvis.contracts import Parent
from jarvis.retrieval.identifier_probe import CUTOFF, Case, defining_cases, first_rank, summarize


def _p(pid, section):
    return Parent(parent_id=pid, document_id="d", section=section, text="texto", version="1", token_count=1)


def test_defining_cases_use_the_last_title_and_group_parts_and_siblings():
    cases = {c.identifier: c.relevant for c in defining_cases([
        _p("a", "3 MQTT > 3.3. Descripcion > 3.3.2. AT+QMTOPEN  Abre la conexion"),
        _p("b", "3.3.1. AT+QMTCFG  Configura (parte 1/2)"),
        _p("c", "3.3.1. AT+QMTCFG  Configura (parte 2/2)"),
        _p("d", '11.1.3. AT+QCFG="OOSScheme"  Configura'),
        _p("e", '11.1.4. AT+QCFG="band"  Configura'),
        _p("f", "6.1. Ejemplo de operacion MQTT"),  # su cuerpo puede nombrar AT+QMTOPEN; el título no
        _p("g", "AT+XYZ no es titulo de una seccion hija > 1 Introduccion"),
    ])}
    assert cases["AT+QMTOPEN"] == {"a"}
    assert cases["AT+QMTCFG"] == {"b", "c"}
    assert cases["AT+QCFG"] == {"d", "e"}  # un comando con varias secciones: cualquiera cuenta
    assert "AT+XYZ" not in cases  # solo cuenta el último elemento de la ruta


def test_first_rank_is_one_based_and_respects_the_cutoff():
    relevant = frozenset({"x"})
    assert first_rank(["x", "y"], relevant) == 1
    assert first_rank(["y", "z", "x"], relevant) == 3
    assert first_rank(["y"], relevant) is None
    assert first_rank([f"p{i}" for i in range(CUTOFF)] + ["x"], relevant) is None  # fuera del top 10
    assert first_rank([], relevant) is None


def test_summarize_computes_hit_at_1_hit_at_5_and_mrr():
    h1, h5, mrr = summarize([1, 2, None, 6])
    assert h1 == pytest.approx(0.25)
    assert h5 == pytest.approx(0.5)
    assert mrr == pytest.approx((1 + 0.5 + 0 + 1 / 6) / 4)
    assert summarize([]) == (0.0, 0.0, 0.0)


def test_case_is_hashable_data():
    assert Case("AT+X", frozenset({"a"})) == Case("AT+X", frozenset({"a"}))

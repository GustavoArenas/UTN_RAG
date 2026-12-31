"""Búsqueda léxica BM25 sobre los hijos (AGENTS.md 8 y 8.1; consigna Fase 2).

El tokenizador conserva los identificadores completos (`AT+QMTOPEN`) además de su forma sin
prefijo (`qmtopen`), para que lo encuentren tanto la consulta exacta como el nombre suelto.
No hay stemming ni stopwords: un código raro no se descarta.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable

from rank_bm25 import BM25Okapi

from jarvis.contracts import Child, ChildHit

# Caracteres que pueden formar parte de un identificador: letras, dígitos, _ + - . /
_TOKEN = re.compile(r"[\w+\-./]+(?:=\?|\?|=)?")
_HAS_DIGIT = re.compile(r"\d")
_SPLIT_PARTS = re.compile(r"[_\-/.]")
_MIN_PART = 2


class _PositiveIdfBM25(BM25Okapi):
    """BM25 Okapi con el IDF de Lucene: log(1 + (N - n + 0.5) / (n + 0.5)).

    El IDF clásico de `BM25Okapi` vale 0 cuando un término está en la mitad de los documentos y es
    negativo si está en más; un término que sí coincide quedaba con puntaje cero o negativo. Con esta
    variante cualquier coincidencia puntúa positivo. k1 y b se usan igual.
    """

    def _calc_idf(self, nd: dict[str, int]) -> None:
        self.idf = {
            word: math.log(1 + (self.corpus_size - freq + 0.5) / (freq + 0.5)) for word, freq in nd.items()
        }


class UnsupportedFilterError(ValueError):
    """Se pidió un filtro que el índice no puede aplicar. No se ignora ni se amplía en silencio."""


def tokenize(text: str) -> list[str]:
    """Tokens en minúsculas. Un mismo texto siempre da la misma lista."""
    out: list[str] = []
    for raw in _TOKEN.findall(text):
        token = raw.lower().strip("./-")
        if not token:
            continue
        variants = [token]
        base = token.rstrip("=?")  # 'at+qmtopen=?' -> 'at+qmtopen' (las formas del comando se conservan)
        if base and base != token:
            variants.append(base)
        core = base.lstrip("+")
        if core.startswith("at+") and len(core) > 3:
            variants.append(core[3:])  # 'at+qmtopen' -> 'qmtopen'
        elif base.startswith("+") and core:
            variants.append(core)  # URC '+qmtopen' -> 'qmtopen'
        if core and not core.startswith("at+") and not _HAS_DIGIT.search(core):
            parts = [p for p in _SPLIT_PARTS.split(core) if len(p) >= _MIN_PART]
            if len(parts) > 1:
                variants.extend(parts)  # 'tcp_connectid' -> 'tcp', 'connectid'
        out.extend(dict.fromkeys(variants))
    return out


def lexical_text(child: Child) -> str:
    """Texto que se indexa: la sección (con el nombre del comando) y el texto literal del hijo."""
    section = str(child.metadata.get("section", ""))
    return f"{section}\n{child.text}" if section else child.text


class LexicalIndex:
    def __init__(self, children: Iterable[Child], *, k1: float, b: float) -> None:
        self._children = list(children)
        if not self._children:
            raise ValueError("No se puede construir un índice léxico sin hijos")
        docs = [tokenize(lexical_text(c)) for c in self._children]
        self._doc_tokens = [set(d) for d in docs]
        self._bm25 = _PositiveIdfBM25(docs, k1=k1, b=b)

    @property
    def children(self) -> list[Child]:
        return list(self._children)

    def search(self, query: str, top_k: int, allowed: set[str] | None = None) -> list[ChildHit]:
        """Hijos con coincidencia real, ordenados por score; empates por child_id."""
        if top_k <= 0:
            raise ValueError("top_k debe ser positivo")
        terms = list(dict.fromkeys(tokenize(query)))
        if not terms:
            return []
        term_set = set(terms)
        scores = self._bm25.get_scores(terms)
        scored = [
            (child, float(score))
            for child, score, tokens in zip(self._children, scores, self._doc_tokens)
            if score > 0 and (term_set & tokens) and (allowed is None or child.child_id in allowed)
        ]
        scored.sort(key=lambda pair: (-pair[1], pair[0].child_id))
        return [
            ChildHit(
                child_id=child.child_id, parent_id=child.parent_id,
                rank=rank, score=score, retrieval_method="lexical",
            )
            for rank, (child, score) in enumerate(scored[:top_k], start=1)
        ]

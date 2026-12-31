"""Identificadores exactos en la consulta y rescate de padres (AGENTS.md 8 y 8.1).

Un identificador explícito (por ejemplo `AT+QMTOPEN`) se busca de forma literal en los hijos,
con límite de palabra: `AT+QMTOPEN` no coincide con `AT+QMTOPENX`. El rescate se registra aparte
del ranking híbrido; es una intervención etiquetada, no parte del ranking.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from jarvis.contracts import Child

_QUERY_ID = re.compile(r"\bAT\+[A-Za-z][A-Za-z0-9]*", re.IGNORECASE)


@dataclass(frozen=True)
class ExactMatch:
    parent_id: str
    child_id: str
    identifier: str
    kind: str  # "definition": el título de la sección lo nombra; "mention": solo aparece en el texto


def query_identifiers(query: str) -> list[str]:
    """Comandos AT de la consulta, en mayúsculas y sin repetir. El manual los escribe en mayúsculas."""
    return list(dict.fromkeys(m.group(0).upper() for m in _QUERY_ID.finditer(query)))


def _contains(text: str, identifier: str) -> bool:
    return re.search(re.escape(identifier) + r"(?![A-Za-z0-9])", text, re.IGNORECASE) is not None


def find_exact_matches(identifiers: list[str], children: Iterable[Child]) -> list[ExactMatch]:
    """Hijos cuyo texto contiene literalmente el identificador, con definición antes que mención."""
    matches: list[ExactMatch] = []
    for child in children:
        section = str(child.metadata.get("section", ""))
        for identifier in identifiers:
            if identifier not in child.identifiers:
                continue
            kind = "definition" if _contains(section, identifier) else "mention"
            matches.append(ExactMatch(child.parent_id, child.child_id, identifier, kind))
    matches.sort(key=lambda m: (m.kind != "definition", m.child_id, m.identifier))
    return matches

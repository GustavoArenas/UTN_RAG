"""Estadísticas de texto por página de un PDF (AGENTS.md 6 y 6.1).

Sirve para marcar páginas con poco texto extraíble que requieren revisión.
Un conteo bajo es una señal de revisión, no prueba de que la página sea escaneada.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

# AGENTS.md 6.1: se revisan las páginas con menos de 50 caracteres extraíbles.
DEFAULT_MIN_CHARS = 50


class PdfReadError(Exception):
    """No se pudo abrir o leer el PDF. No se reemplaza por una lista vacía."""


@dataclass(frozen=True)
class PageStat:
    page_number: int  # página física, base 1
    char_count: int  # caracteres no blancos


@dataclass(frozen=True)
class PdfStats:
    page_count: int
    pages: tuple[PageStat, ...]
    low_text_pages: tuple[int, ...]  # números de página bajo el umbral
    engine_warnings: tuple[str, ...] = field(default_factory=tuple)


def compute_page_stats(path: Path, min_chars: int = DEFAULT_MIN_CHARS) -> PdfStats:
    path = Path(path)
    pymupdf.TOOLS.mupdf_warnings()  # vacía avisos previos para atribuir solo los de este archivo
    try:
        with pymupdf.open(path) as doc:
            pages = tuple(
                PageStat(page_number=index, char_count=len("".join(page.get_text().split())))
                for index, page in enumerate(doc, start=1)
            )
    except Exception as exc:  # pymupdf lanza tipos distintos según el daño del archivo
        raise PdfReadError(f"No se pudo leer {path.name}: {exc}") from exc

    warnings = tuple(
        line for line in (pymupdf.TOOLS.mupdf_warnings() or "").splitlines() if line.strip()
    )
    return PdfStats(
        page_count=len(pages),
        pages=pages,
        low_text_pages=tuple(p.page_number for p in pages if p.char_count < min_chars),
        engine_warnings=warnings,
    )

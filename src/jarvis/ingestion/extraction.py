"""Extracción de texto de PDF y segmentación por marcadores (AGENTS.md 6 y 6.3).

Salida: una lista ordenada de `Segment`, uno por entrada del índice (marcadores) del PDF.
Es el insumo del chunking padre/hijo (T3); aquí no se divide por tamaño ni se tokeniza.

Reglas aplicadas:
- Orden de lectura por posición (arriba a abajo, izquierda a derecha).
- Se descartan solo encabezados y pies repetidos en el margen de varias páginas.
- Las secciones de índice (Contents, Table Index...) se marcan `toc` y no se indexan.
- Si un título no se encuentra en su página, se marca `heading_located=False`: no se oculta.
- No hay red ni LLM. Las tablas se extraen como texto; ver limitaciones en reports/extraccion.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from jarvis.ingestion.inventory import sha256_of

# Fracción de la altura de página que se considera margen superior o inferior.
MARGIN_FRACTION = 0.10
# Un texto de margen se considera encabezado/pie si aparece en al menos esta fracción de páginas...
REPEAT_FRACTION = 0.40
# ...y en al menos este número de páginas.
REPEAT_MIN_PAGES = 3

TOC_TITLES = frozenset(
    {"contents", "table of contents", "table index", "figure index", "list of tables", "list of figures"}
)


class ExtractionError(Exception):
    """El archivo no coincide con lo autorizado o no se pudo procesar."""


@dataclass(frozen=True)
class Block:
    page: int  # página física, base 1
    y0: float
    y1: float
    text: str


@dataclass(frozen=True)
class Segment:
    index: int
    kind: str  # "content", "toc" o "front_matter"
    title: str
    level: int  # 0 para front_matter
    section_path: tuple[str, ...]
    page_start: int
    page_end: int
    text: str
    heading_located: bool
    # Página física de cada bloque; `text` es la unión de los bloques con "\n\n", así que
    # len(block_pages) == len(text.split("\n\n")). Permite ubicar páginas al subdividir una sección.
    block_pages: tuple[int, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ExtractedDocument:
    document_id: str
    source_file: str
    source_sha256: str
    page_count: int
    segments: tuple[Segment, ...]
    removed_margin_blocks: int
    margin_signatures: tuple[str, ...]
    warnings: tuple[str, ...] = field(default_factory=tuple)


def _norm(text: str) -> str:
    return " ".join(text.split())


# Un parámetro como <host_name> que el PDF parte con un salto de línea en medio: "<h\nost_name>".
# Solo une identificadores sin espacios; no toca "<CR>\n<LF>" porque ahí el primero ya cierra con ">".
_SPLIT_PLACEHOLDER = re.compile(r"<([\w/.\-]*)\n([\w/.\-]*)>")


def _clean_block_text(text: str) -> str:
    cleaned = "\n".join(line.rstrip() for line in text.splitlines() if line.strip())
    return _SPLIT_PLACEHOLDER.sub(r"<\1\2>", cleaned)


# Largo mínimo para aceptar un bloque que solo trae el comienzo de un título partido en varias líneas.
MIN_PARTIAL_HEADING_CHARS = 12
_LEADING_NUMBER = re.compile(r"^\d+(?:\.\d+)*\.?\s+")


def _heading_matches(block_text: str, wanted: str) -> bool:
    """`wanted` es el título del marcador, normalizado y en minúsculas.

    Un título largo puede partirse en dos bloques: se acepta que el bloque sea el comienzo del título.
    """
    block = _norm(block_text).casefold()
    if block.startswith(wanted):
        return True
    if len(block) >= MIN_PARTIAL_HEADING_CHARS and wanted.startswith(block):
        return True
    # Algunos PDF numeran los títulos sin que el número exista como texto: el marcador dice
    # "3.1. AT Command Introduction" y la página solo trae "AT Command Introduction".
    unnumbered = _LEADING_NUMBER.sub("", wanted)
    return (
        unnumbered != wanted
        and len(unnumbered) >= MIN_PARTIAL_HEADING_CHARS
        and block.startswith(unnumbered)
    )


def _signature(text: str) -> str:
    """Firma de un texto de margen: sin números, para que '22 / 165' y '23 / 165' coincidan."""
    return re.sub(r"\d+", "#", _norm(text))


def read_blocks(doc: pymupdf.Document) -> list[Block]:
    blocks: list[Block] = []
    for page_index, page in enumerate(doc, start=1):
        for x0, y0, x1, y1, text, _no, block_type in page.get_text("blocks", sort=True):
            if block_type != 0:  # 0 = texto; las imágenes no aportan texto
                continue
            cleaned = _clean_block_text(text)
            if cleaned:
                blocks.append(Block(page=page_index, y0=y0, y1=y1, text=cleaned))
    return blocks


def remove_margin_repeats(
    blocks: list[Block], page_heights: dict[int, float], page_count: int
) -> tuple[list[Block], list[str], int]:
    """Quita encabezados y pies repetidos. Devuelve (bloques, firmas quitadas, cantidad quitada)."""

    def in_margin(b: Block) -> bool:
        h = page_heights[b.page]
        return b.y1 <= h * MARGIN_FRACTION or b.y0 >= h * (1 - MARGIN_FRACTION)

    pages_by_signature: dict[str, set[int]] = {}
    for b in blocks:
        if in_margin(b):
            pages_by_signature.setdefault(_signature(b.text), set()).add(b.page)

    threshold = max(REPEAT_MIN_PAGES, REPEAT_FRACTION * page_count)
    repeated = {s for s, pages in pages_by_signature.items() if len(pages) >= threshold}

    kept = [b for b in blocks if not (in_margin(b) and _signature(b.text) in repeated)]
    return kept, sorted(repeated), len(blocks) - len(kept)


def build_segments(blocks: list[Block], toc: list[list]) -> tuple[list[Segment], list[str]]:
    """Corta `blocks` en segmentos según el índice. `toc` son filas [nivel, título, página]."""
    warnings: list[str] = []
    entries: list[tuple[int, str, int]] = []
    for level, title, page in toc:
        if page < 1:
            warnings.append(f"Marcador sin página válida, ignorado: {title!r}")
            continue
        entries.append((int(level), str(title), int(page)))

    starts: list[tuple[int, bool]] = []  # (índice de bloque, título localizado)
    pointer = 0
    for _level, title, page in entries:
        wanted = _norm(title).casefold()
        found = None
        for i in range(pointer, len(blocks)):
            if blocks[i].page > page:
                break
            if blocks[i].page == page and _heading_matches(blocks[i].text, wanted):
                found = i
                break
        if found is not None:
            starts.append((found, True))
            pointer = found + 1
        else:
            fallback = next((i for i in range(pointer, len(blocks)) if blocks[i].page >= page), len(blocks))
            starts.append((fallback, False))
            pointer = fallback
            warnings.append(f"Título no localizado en la página {page}: {title!r}")

    segments: list[Segment] = []
    first_start = starts[0][0] if starts else len(blocks)
    if first_start > 0:
        front = blocks[:first_start]
        segments.append(
            Segment(
                index=0,
                kind="front_matter",
                title="(front matter)",
                level=0,
                section_path=(),
                page_start=front[0].page,
                page_end=front[-1].page,
                text="\n\n".join(b.text for b in front),
                heading_located=True,
                block_pages=tuple(b.page for b in front),
            )
        )

    stack: list[tuple[int, str]] = []
    for n, ((level, title, page), (start, located)) in enumerate(zip(entries, starts)):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(blocks)
        chunk = blocks[start:end]
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, title))
        segments.append(
            Segment(
                index=len(segments),
                kind="toc" if _norm(title).casefold() in TOC_TITLES else "content",
                title=_norm(title),
                level=level,
                section_path=tuple(_norm(t) for _, t in stack),
                page_start=chunk[0].page if chunk else page,
                page_end=chunk[-1].page if chunk else page,
                text="\n\n".join(b.text for b in chunk),
                heading_located=located,
                block_pages=tuple(b.page for b in chunk),
            )
        )
    return segments, warnings


def extract_document(
    path: Path, document_id: str, expected_sha256: str | None = None
) -> ExtractedDocument:
    path = Path(path)
    if not path.is_file():
        raise ExtractionError(f"No existe el archivo: {path}")
    actual = sha256_of(path)
    if expected_sha256 is not None and actual != expected_sha256:
        raise ExtractionError(
            f"{path.name}: el SHA-256 no coincide con lo autorizado en corpus.yaml"
        )
    try:
        with pymupdf.open(path) as doc:
            page_heights = {i: p.rect.height for i, p in enumerate(doc, start=1)}
            blocks = read_blocks(doc)
            toc = doc.get_toc()
            page_count = doc.page_count
    except Exception as exc:
        raise ExtractionError(f"No se pudo leer {path.name}: {exc}") from exc

    warnings: list[str] = []
    if not toc:
        warnings.append("El PDF no tiene marcadores: no se puede segmentar por secciones.")
    blocks, signatures, removed = remove_margin_repeats(blocks, page_heights, page_count)
    segments, seg_warnings = build_segments(blocks, toc)
    return ExtractedDocument(
        document_id=document_id,
        source_file=path.name,
        source_sha256=actual,
        page_count=page_count,
        segments=tuple(segments),
        removed_margin_blocks=removed,
        margin_signatures=tuple(signatures),
        warnings=tuple(warnings + seg_warnings),
    )

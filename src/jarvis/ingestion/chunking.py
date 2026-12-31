"""Chunking padre/hijo (AGENTS.md 6, 6.3 y 7.1; consigna Fase 1).

Entrada: un `ExtractedDocument` (T2). Salida: `Parent` y `Child` de `contracts.py`.

- Padre = una sección del documento (un comando AT completo, por ejemplo). Si supera el
  tamaño objetivo se subdivide por bloques, y cada parte repite el título de la sección.
- Hijo = fragmento corto dentro de un padre (es lo que se embebe y se busca).
  Se corta con un splitter recursivo (párrafos, líneas, palabras) y nunca cruza de un padre a otro.
- Los tamaños salen de `config/rag.yaml` (`Settings.chunking`); no hay números repetidos aquí.
- Los IDs son estables: salen de documento, versión, sección, posición y contenido.

Los tokens se estiman con una aproximación documentada (`approx_token_count`); el contador es
inyectable para reemplazarlo por el del proveedor cuando esté disponible.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from langchain_text_splitters import RecursiveCharacterTextSplitter

from jarvis.contracts import Child, Parent
from jarvis.ingestion.extraction import ExtractedDocument, Segment
from jarvis.settings import ChunkingConfig

CHUNKER_VERSION = "1"
# Aproximación: ~4 caracteres por token. Es una estimación, no el conteo del modelo.
CHARS_PER_TOKEN_APPROX = 4
# Un segmento con menos texto que esto (título incluido) no tiene contenido propio.
MIN_SEGMENT_CHARS = 40

# Comandos AT tal como aparecen literalmente en el texto (p. ej. AT+QMTOPEN).
_AT_IDENTIFIER = re.compile(r"\bAT\+[A-Z][A-Z0-9]*\b")

TokenCounter = Callable[[str], int]


def approx_token_count(text: str) -> int:
    return -(-len(text) // CHARS_PER_TOKEN_APPROX)  # techo


@dataclass(frozen=True)
class Skipped:
    title: str
    reason: str  # "toc", "front_matter" o "sin_contenido"


@dataclass(frozen=True)
class ChunkedDocument:
    document_id: str
    version: str
    parents: tuple[Parent, ...]
    children: tuple[Child, ...]
    skipped: tuple[Skipped, ...]
    subdivided_sections: tuple[str, ...]  # secciones que se partieron en varios padres
    warnings: tuple[str, ...] = field(default_factory=tuple)


def _short_hash(*parts: str) -> str:
    digest = hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()
    return digest[:8]


def extract_identifiers(text: str) -> list[str]:
    """Comandos AT presentes literalmente en `text`, sin repetir, en orden de aparición."""
    return list(dict.fromkeys(_AT_IDENTIFIER.findall(text)))


@dataclass(frozen=True)
class _Part:
    text: str
    # (inicio, fin, página) de cada bloque dentro de `text`, para ubicar páginas de los hijos.
    spans: tuple[tuple[int, int, int], ...]


def _title_line(segment: Segment) -> str:
    return segment.text.split("\n\n", 1)[0].split("\n", 1)[0]


def _make_part(blocks: list[str], pages: list[int], prefix: str | None) -> _Part:
    pieces: list[str] = []
    pages_out: list[int] = []
    if prefix is not None:
        pieces.append(prefix)
        pages_out.append(pages[0])
    pieces.extend(blocks)
    pages_out.extend(pages)

    spans: list[tuple[int, int, int]] = []
    cursor = 0
    for piece, page in zip(pieces, pages_out):
        spans.append((cursor, cursor + len(piece), page))
        cursor += len(piece) + 2  # "\n\n"
    return _Part(text="\n\n".join(pieces), spans=tuple(spans))


def split_into_parts(segment: Segment, parent_target_tokens: int, count: TokenCounter) -> list[_Part]:
    """Parte un segmento en uno o más padres, cortando solo entre bloques."""
    blocks = segment.text.split("\n\n")
    if len(segment.block_pages) != len(blocks):
        # Sin páginas por bloque no se puede ubicar cada parte: se usa la página del segmento.
        pages = [segment.page_start] * len(blocks)
    else:
        pages = list(segment.block_pages)

    if count(segment.text) <= parent_target_tokens:
        return [_make_part(blocks, pages, prefix=None)]

    title = _title_line(segment)
    parts: list[_Part] = []
    cur_blocks: list[str] = []
    cur_pages: list[int] = []
    for index, (block, page) in enumerate(zip(blocks, pages)):
        candidate = cur_blocks + [block]
        prefix = None if not parts else title
        size = count("\n\n".join(([prefix] if prefix else []) + candidate))
        only_title_so_far = not parts and len(cur_blocks) == 1  # el primer bloque es el título
        if cur_blocks and size > parent_target_tokens and not only_title_so_far:
            parts.append(_make_part(cur_blocks, cur_pages, prefix=None if not parts else title))
            cur_blocks, cur_pages = [block], [page]
        else:
            cur_blocks, cur_pages = candidate, cur_pages + [page]
    if cur_blocks:
        parts.append(_make_part(cur_blocks, cur_pages, prefix=None if not parts else title))
    return parts


def _page_at(spans: tuple[tuple[int, int, int], ...], offset: int) -> int:
    for start, end, page in spans:
        if start <= offset < end + 2:
            return page
    return spans[-1][2]


def _glue_title(text: str) -> str:
    """Evita que el título de la sección quede como un hijo aparte, sin contenido.

    Cambia el primer "\\n\\n" por " \\n" (misma longitud): el splitter ya no corta ahí, y los
    desplazamientos siguen valiendo para el texto original, que es el que se guarda en el hijo.
    """
    head, sep, rest = text.partition("\n\n")
    return f"{head} \n{rest}" if sep else text


def _build_splitter(cfg: ChunkingConfig, count: TokenCounter) -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=cfg.child_target_tokens,
        chunk_overlap=cfg.child_overlap_tokens,
        length_function=count,
        separators=["\n\n", "\n", " ", ""],
    )


class ChunkingError(Exception):
    """El splitter devolvió un fragmento que no se encuentra en el texto del padre."""


def _locate(text: str, pieces: list[str]) -> list[tuple[int, int]]:
    """Posición (inicio, fin exclusivo) de cada fragmento dentro de `text`, en orden.

    No usa `add_start_index` de la librería: ahí el retroceso por solapamiento se cuenta en
    caracteres aunque el tamaño se mida en tokens, y puede devolver -1.
    """
    spans: list[tuple[int, int]] = []
    search_from = 0
    for piece in pieces:
        start = text.find(piece, search_from)
        if start < 0:
            raise ChunkingError(f"Fragmento no encontrado en el padre: {piece[:60]!r}")
        spans.append((start, start + len(piece)))
        search_from = start + 1  # el siguiente fragmento empieza después de este inicio
    return spans


def chunk_document(
    doc: ExtractedDocument,
    *,
    version: str,
    cfg: ChunkingConfig,
    title: str | None = None,
    count: TokenCounter = approx_token_count,
) -> ChunkedDocument:
    splitter = _build_splitter(cfg, count)
    parents: list[Parent] = []
    children: list[Child] = []
    skipped: list[Skipped] = []
    subdivided: list[str] = []
    warnings: list[str] = []

    for segment in doc.segments:
        if segment.kind != "content":
            skipped.append(Skipped(segment.title, segment.kind))
            continue
        if len(segment.text.strip()) < MIN_SEGMENT_CHARS:
            skipped.append(Skipped(segment.title, "sin_contenido"))
            continue

        parts = split_into_parts(segment, cfg.parent_target_tokens, count)
        if len(parts) > 1:
            subdivided.append(segment.title)
        for part in parts:
            if count(part.text) > cfg.parent_target_tokens:
                warnings.append(
                    f"Un solo bloque de «{segment.title}» supera el tamaño objetivo del padre "
                    f"({count(part.text)} tokens aprox.); no se corta dentro de un bloque."
                )
        section = " > ".join(segment.section_path)

        for part_no, part in enumerate(parts, start=1):
            label = section if len(parts) == 1 else f"{section} (parte {part_no}/{len(parts)})"
            parent_id = (
                f"{doc.document_id}:p{len(parents):04d}-"
                f"{_short_hash(doc.document_id, version, label, part.text)}"
            )
            pages = [p for _, _, p in part.spans]
            parents.append(
                Parent(
                    parent_id=parent_id,
                    document_id=doc.document_id,
                    section=label,
                    page_start=min(pages),
                    page_end=max(pages),
                    text=part.text,
                    version=version,
                    token_count=count(part.text),
                )
            )

            glued = _glue_title(part.text)
            pieces = splitter.split_text(glued)
            for position, (start, stop) in enumerate(_locate(glued, pieces)):
                end = stop - 1
                child_text = part.text[start:stop]  # literal del padre, no el texto pegado
                children.append(
                    Child(
                        child_id=f"{parent_id}:c{position:02d}-{_short_hash(parent_id, child_text)}",
                        parent_id=parent_id,
                        document_id=doc.document_id,
                        text=child_text,
                        page_start=_page_at(part.spans, start),
                        page_end=_page_at(part.spans, max(start, end)),
                        position=position,
                        identifiers=extract_identifiers(child_text),
                        metadata={
                            "section": label,
                            "section_path": section,
                            "document_title": title or doc.document_id,
                            "source": doc.source_file,
                            "version": version,
                            "chunker_version": CHUNKER_VERSION,
                        },
                    )
                )

    return ChunkedDocument(
        document_id=doc.document_id,
        version=version,
        parents=tuple(parents),
        children=tuple(children),
        skipped=tuple(skipped),
        subdivided_sections=tuple(subdivided),
        warnings=tuple(warnings),
    )

"""Corre el chunking del piloto y escribe `reports/chunking.md`.

Uso:  python -m jarvis.ingestion.chunking_report
Lee data/staging/extracted/*.json (generado por extraction_report) y escribe
data/staging/chunks/<document_id>.json. Todo local; sin marcas de tiempo en el informe.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

import yaml

from jarvis.ingestion.chunk_store import write_chunked
from jarvis.ingestion.chunking import ChunkedDocument, chunk_document
from jarvis.ingestion.extraction import ExtractedDocument, Segment
from jarvis.ingestion.extraction_report import ALLOWED_STATUS
from jarvis.settings import REPO_ROOT, ChunkingConfig, load_settings

DEFAULT_EXTRACTED_DIR = REPO_ROOT / "data" / "staging" / "extracted"
DEFAULT_CHUNKS_DIR = REPO_ROOT / "data" / "staging" / "chunks"
DEFAULT_CORPUS_FILE = REPO_ROOT / "config" / "corpus.yaml"
DEFAULT_REPORT = REPO_ROOT / "reports" / "chunking.md"
SAMPLE_IDENTIFIER = "AT+QMTOPEN"
EXCERPT_CHARS = 280


def load_extracted(path: Path) -> ExtractedDocument:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    segments = tuple(
        Segment(
            index=s["index"], kind=s["kind"], title=s["title"], level=s["level"],
            section_path=tuple(s["section_path"]), page_start=s["page_start"], page_end=s["page_end"],
            text=s["text"], heading_located=s["heading_located"],
            block_pages=tuple(s.get("block_pages", ())),
        )
        for s in data["segments"]
    )
    return ExtractedDocument(
        document_id=data["document_id"], source_file=data["source_file"],
        source_sha256=data["source_sha256"], page_count=data["page_count"], segments=segments,
        removed_margin_blocks=data["removed_margin_blocks"],
        margin_signatures=tuple(data["margin_signatures"]), warnings=tuple(data["warnings"]),
    )


def _stats(values: list[int]) -> str:
    if not values:
        return "sin datos"
    ordered = sorted(values)
    p95 = ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))]
    return f"mín {ordered[0]} · mediana {int(statistics.median(ordered))} · p95 {p95} · máx {ordered[-1]}"


def _sample(docs: list[ChunkedDocument], identifier: str) -> list[str]:
    """Traza documento → hijo → padre para el primer hijo que define `identifier` (Fase 1)."""
    for doc in docs:
        parents = {p.parent_id: p for p in doc.parents}
        for child in doc.children:
            parent = parents[child.parent_id]
            if identifier in child.identifiers and identifier in parent.section:
                lines = [
                    f"Identificador buscado: `{identifier}`",
                    f"- Documento: `{doc.document_id}` (versión {doc.version})",
                    f"- Hijo `{child.child_id}`: páginas {child.page_start}-{child.page_end}, "
                    f"posición {child.position}, ~{-(-len(child.text) // 4)} tokens",
                    f"  - texto: «{' '.join(child.text.split())[:EXCERPT_CHARS]}…»",
                    f"- Padre `{parent.parent_id}`: sección «{parent.section}», "
                    f"páginas {parent.page_start}-{parent.page_end}, {parent.token_count} tokens",
                    f"  - hijos de este padre: {sum(c.parent_id == parent.parent_id for c in doc.children)}",
                    "- Lo que se enviaría a generar: el texto completo del padre (no el hijo).",
                ]
                return lines
    return [f"No se encontró un hijo que defina `{identifier}`."]


def render(docs: list[ChunkedDocument], cfg: ChunkingConfig) -> str:
    all_parents = [p for d in docs for p in d.parents]
    all_children = [c for d in docs for c in d.children]
    lines = [
        "# Chunking padre/hijo del piloto",
        "",
        "Generado por `python -m jarvis.ingestion.chunking_report`. Procesamiento 100 % local.",
        f"Objetivos (config/rag.yaml): padre {cfg.parent_target_tokens} tokens, "
        f"hijo {cfg.child_target_tokens}, solapamiento {cfg.child_overlap_tokens}.",
        "Los tokens son una aproximación de 4 caracteres por token, no el conteo del modelo.",
        "",
        "## Totales",
        "",
        f"- Documentos: {len(docs)}. Padres: {len(all_parents)}. Hijos: {len(all_children)}.",
        f"- Tokens por padre: {_stats([p.token_count for p in all_parents])}.",
        f"- Tokens por hijo (aprox.): {_stats([-(-len(c.text) // 4) for c in all_children])}.",
        f"- Hijos con algún identificador AT: {sum(bool(c.identifiers) for c in all_children)}.",
        "",
        "## Por documento",
        "",
        "| documento | versión | padres | hijos | omitidos | secciones subdivididas |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for d in docs:
        lines.append(
            f"| {d.document_id} | {d.version} | {len(d.parents)} | {len(d.children)} | "
            f"{len(d.skipped)} | {len(d.subdivided_sections)} |"
        )
    lines += ["", "## Secciones subdivididas en varios padres", ""]
    sub = [(d.document_id, t) for d in docs for t in d.subdivided_sections]
    lines += [f"- `{doc_id}`: {t}" for doc_id, t in sub] or ["Ninguna."]
    lines += ["", "## Omitidos (no se indexan)", ""]
    for d in docs:
        by_reason: dict[str, int] = {}
        for s in d.skipped:
            by_reason[s.reason] = by_reason.get(s.reason, 0) + 1
        lines.append(f"- `{d.document_id}`: {by_reason or 'ninguno'}")
    warns = [(d.document_id, w) for d in docs for w in d.warnings]
    lines += ["", "## Avisos", ""] + ([f"- `{i}`: {w}" for i, w in warns] or ["Ninguno."])
    lines += ["", "## Muestra documento → hijo → padre (Fase 1)", ""] + _sample(docs, SAMPLE_IDENTIFIER)
    lines.append("")
    return "\n".join(lines)


def main(
    extracted_dir: Path = DEFAULT_EXTRACTED_DIR,
    chunks_dir: Path = DEFAULT_CHUNKS_DIR,
    corpus_file: Path = DEFAULT_CORPUS_FILE,
    report: Path = DEFAULT_REPORT,
    cfg: ChunkingConfig | None = None,
) -> Path:
    cfg = cfg or load_settings().chunking
    entries = yaml.safe_load(Path(corpus_file).read_text(encoding="utf-8"))["documents"]
    docs: list[ChunkedDocument] = []
    for entry in entries:
        if entry.get("status") not in ALLOWED_STATUS:
            continue
        extracted = load_extracted(Path(extracted_dir) / f"{entry['document_id']}.json")
        chunked = chunk_document(
            extracted, version=str(entry["version"]), cfg=cfg, title=entry.get("title")
        )
        write_chunked(chunked, chunks_dir)
        docs.append(chunked)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render(docs, cfg), encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    print(f"Informe escrito en {main()}")

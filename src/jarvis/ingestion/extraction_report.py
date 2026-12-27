"""Extrae el piloto de `config/corpus.yaml` y escribe resultados y un informe de calidad.

Uso:  python -m jarvis.ingestion.extraction_report
- data/staging/extracted/<document_id>.json  (local, ignorado por Git)
- reports/extraccion.md                      (sin marcas de tiempo, reproducible)

Solo procesa documentos con estado approved_local o approved_external. Todo es local.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import yaml

from jarvis.ingestion.extraction import ExtractedDocument, ExtractionError, extract_document
from jarvis.settings import REPO_ROOT

DEFAULT_MANUALS_DIR = REPO_ROOT / "data" / "manuals"
DEFAULT_CORPUS_FILE = REPO_ROOT / "config" / "corpus.yaml"
DEFAULT_STAGING_DIR = REPO_ROOT / "data" / "staging" / "extracted"
DEFAULT_REPORT = REPO_ROOT / "reports" / "extraccion.md"

ALLOWED_STATUS = frozenset({"approved_local", "approved_external"})
NEAR_EMPTY_CHARS = 40
# Aproximación documentada: ~4 caracteres por token. El conteo real lo hace el chunking (T3).
CHARS_PER_TOKEN_APPROX = 4
PARENT_TARGET_TOKENS = 1600  # AGENTS.md 6 / config/rag.yaml


def select_documents(corpus_file: Path) -> list[dict]:
    with Path(corpus_file).open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return [d for d in data.get("documents") or [] if d.get("status") in ALLOWED_STATUS]


def write_json(doc: ExtractedDocument, staging_dir: Path) -> Path:
    staging_dir.mkdir(parents=True, exist_ok=True)
    path = staging_dir / f"{doc.document_id}.json"
    path.write_text(
        json.dumps(asdict(doc), ensure_ascii=False, indent=2), encoding="utf-8", newline="\n"
    )
    return path


def _doc_section(doc: ExtractedDocument) -> list[str]:
    content = [s for s in doc.segments if s.kind == "content"]
    toc = sum(s.kind == "toc" for s in doc.segments)
    front = sum(s.kind == "front_matter" for s in doc.segments)
    not_located = [s.title for s in doc.segments if not s.heading_located]
    near_empty = [s for s in content if len(s.text.strip()) < NEAR_EMPTY_CHARS]
    limit_chars = PARENT_TARGET_TOKENS * CHARS_PER_TOKEN_APPROX
    oversize = sorted((s for s in content if len(s.text) > limit_chars), key=lambda s: -len(s.text))

    lines = [
        f"### {doc.document_id}",
        "",
        f"- Archivo: `{doc.source_file}` (SHA-256 `{doc.source_sha256[:12]}…`)",
        f"- Páginas: {doc.page_count}. Segmentos: {len(doc.segments)} "
        f"({len(content)} contenido, {toc} índice, {front} portada).",
        f"- Encabezados/pies repetidos descartados: {doc.removed_margin_blocks} bloques.",
        f"- Títulos del índice no localizados en la página: {len(not_located)}.",
        f"- Segmentos de contenido con menos de {NEAR_EMPTY_CHARS} caracteres "
        f"(solo título; el contenido está en subsecciones): {len(near_empty)}.",
        f"- Segmentos que superan ~{PARENT_TARGET_TOKENS} tokens (T3 debe subdividirlos): {len(oversize)}.",
    ]
    for s in not_located:
        lines.append(f"  - no localizado: `{s}`")
    for s in oversize[:5]:
        lines.append(
            f"  - `{s.title}`: {len(s.text)} caracteres (~{len(s.text) // CHARS_PER_TOKEN_APPROX} tokens), "
            f"págs. {s.page_start}-{s.page_end}"
        )
    for w in doc.warnings:
        if "no localizado" not in w:
            lines.append(f"  - aviso: {w}")
    lines.append("")
    return lines


def render_report(docs: list[ExtractedDocument], failures: list[tuple[str, str]]) -> str:
    lines = [
        "# Extracción del piloto",
        "",
        "Generado por `python -m jarvis.ingestion.extraction_report`. Procesamiento 100 % local.",
        "Los tokens son una aproximación (4 caracteres por token); el conteo real lo hace el chunking.",
        "",
        "## Resultados por documento",
        "",
    ]
    for doc in docs:
        lines.extend(_doc_section(doc))
    if failures:
        lines += ["## Documentos con error", ""]
        lines += [f"- `{doc_id}`: {reason}" for doc_id, reason in failures]
        lines.append("")
    lines += [
        "## Limitaciones conocidas (a revisar con muestra visual antes de indexar)",
        "",
        "- Las tablas se extraen como texto en orden de lectura; no se verificó fila por fila "
        "que las columnas queden alineadas (AGENTS.md 6.3).",
        "- El PDF parte algunos parámetros con un salto de línea (`<h` y `ost_name>`). Se unen solo los "
        "parámetros entre `<` y `>` sin espacios dentro del mismo bloque. Cuando la continuación cae en "
        "otra celda de una tabla (por ejemplo `<TCP_conn` y `ectID>` en `AT+QMTCFG`) no se une: "
        "unirlo exigiría inferir la estructura de la tabla.",
        "- El subrayado que marca el valor por defecto de un parámetro (por ejemplo el `0` de «0 Text mode») "
        "no existe en el texto extraído. Esa información se pierde salvo que el texto diga «Default value».",
        "- En párrafos justificados algunas palabras quedan una por línea. No cambia las palabras, "
        "pero conviene normalizarlo al segmentar.",
        "- Los PDF numeran algunos títulos sin que el número exista como texto; el título conserva "
        "el número del marcador.",
        "- La numeración impresa en el pie difiere de la página física (por ejemplo, la página física 23 "
        "dice «22 / 165»). Los rangos del informe usan la página física, base 1.",
        "- Las figuras y diagramas no aportan texto; no se hizo OCR ni análisis visual.",
        "",
    ]
    return "\n".join(lines)


def main(
    manuals_dir: Path = DEFAULT_MANUALS_DIR,
    corpus_file: Path = DEFAULT_CORPUS_FILE,
    staging_dir: Path = DEFAULT_STAGING_DIR,
    report: Path = DEFAULT_REPORT,
) -> Path:
    docs: list[ExtractedDocument] = []
    failures: list[tuple[str, str]] = []
    for entry in select_documents(corpus_file):
        try:
            doc = extract_document(manuals_dir / entry["file"], entry["document_id"], entry.get("sha256"))
        except ExtractionError as exc:
            failures.append((entry["document_id"], str(exc)))
            continue
        write_json(doc, staging_dir)
        docs.append(doc)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_report(docs, failures), encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    print(f"Informe escrito en {main()}")

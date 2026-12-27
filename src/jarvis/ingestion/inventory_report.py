"""Genera `reports/inventario.md` a partir de `data/manuals/` y `config/corpus.yaml`.

Uso:  python -m jarvis.ingestion.inventory_report
Todo es local: no hay llamadas de red. La salida no incluye marcas de tiempo para que
dos corridas sobre los mismos archivos produzcan el mismo informe.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from jarvis.ingestion.inventory import DuplicateGroup, FileRecord, find_duplicates, scan_directory
from jarvis.ingestion.page_stats import DEFAULT_MIN_CHARS, PdfReadError, PdfStats, compute_page_stats
from jarvis.settings import REPO_ROOT

DEFAULT_MANUALS_DIR = REPO_ROOT / "data" / "manuals"
DEFAULT_CORPUS_FILE = REPO_ROOT / "config" / "corpus.yaml"
DEFAULT_OUTPUT = REPO_ROOT / "reports" / "inventario.md"


@dataclass(frozen=True)
class Row:
    record: FileRecord
    stats: PdfStats | None
    error: str | None = None


@dataclass(frozen=True)
class PilotCheck:
    document_id: str
    file: str
    expected_sha256: str
    result: str  # "ok", "hash distinto" o "no encontrado"


def load_pilot(corpus_file: Path) -> list[dict]:
    with Path(corpus_file).open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return list(data.get("documents") or [])


def build_rows(records: list[FileRecord], root: Path, min_chars: int) -> list[Row]:
    rows: list[Row] = []
    for record in records:
        if record.detected_type != "pdf":
            rows.append(Row(record, None, error="no es PDF por contenido"))
            continue
        try:
            rows.append(Row(record, compute_page_stats(root / record.relative_path, min_chars)))
        except PdfReadError as exc:
            rows.append(Row(record, None, error=str(exc)))
    return rows


def check_pilot(pilot: list[dict], records: list[FileRecord]) -> list[PilotCheck]:
    by_path = {r.relative_path: r for r in records}
    checks: list[PilotCheck] = []
    for entry in pilot:
        record = by_path.get(entry["file"])
        if record is None:
            result = "no encontrado"
        elif record.sha256 != entry["sha256"]:
            result = "hash distinto"
        else:
            result = "ok"
        checks.append(PilotCheck(entry["document_id"], entry["file"], entry["sha256"], result))
    return checks


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def render_markdown(
    rows: list[Row],
    duplicates: list[DuplicateGroup],
    checks: list[PilotCheck],
    min_chars: int,
) -> str:
    pilot_files = {c.file for c in checks}
    alias_of = {alias: g.canonical for g in duplicates for alias in g.aliases}
    total_pages = sum(r.stats.page_count for r in rows if r.stats)
    unique_hashes = len({r.record.sha256 for r in rows})

    lines = [
        "# Inventario de documentos fuente",
        "",
        "Generado por `python -m jarvis.ingestion.inventory_report` sobre `data/manuals/`.",
        "Todo el análisis es local: no se envió ningún documento a servicios externos.",
        "",
        "## Resumen",
        "",
        f"- Archivos: {len(rows)} ({unique_hashes} contenidos distintos por SHA-256).",
        f"- Páginas (contando duplicados): {total_pages}.",
        f"- Grupos de duplicados exactos: {len(duplicates)}.",
        f"- Archivos con páginas de menos de {min_chars} caracteres: "
        f"{sum(1 for r in rows if r.stats and r.stats.low_text_pages)}.",
        f"- Archivos con error de lectura: {sum(1 for r in rows if r.error)}.",
        "",
        "## Duplicados exactos",
        "",
    ]
    if duplicates:
        for g in duplicates:
            lines.append(f"- Canónica: `{g.canonical}`")
            lines.extend(f"  - alias: `{alias}`" for alias in g.aliases)
    else:
        lines.append("Ninguno.")

    lines += [
        "",
        "## Piloto (config/corpus.yaml)",
        "",
        "| document_id | archivo | verificación |",
        "|---|---|---|",
    ]
    for c in checks:
        lines.append(f"| {c.document_id} | {_cell(c.file)} | {c.result} |")

    lines += [
        "",
        "## Archivos",
        "",
        "Páginas de poco texto: señal de revisión manual, no prueba de que sean escaneadas.",
        "",
        "| archivo | MB | páginas | páginas con poco texto | notas |",
        "|---|---:|---:|---|---|",
    ]
    for row in rows:
        rec = row.record
        notes = []
        if rec.relative_path in pilot_files:
            notes.append("piloto")
        if rec.relative_path in alias_of:
            notes.append(f"duplicado de {alias_of[rec.relative_path]}")
        if row.error:
            notes.append(f"ERROR: {row.error}")
        elif row.stats and row.stats.engine_warnings:
            notes.append(f"avisos del motor: {len(set(row.stats.engine_warnings))} tipo(s)")
        pages = str(row.stats.page_count) if row.stats else "-"
        low = ", ".join(map(str, row.stats.low_text_pages)) if row.stats and row.stats.low_text_pages else ""
        lines.append(
            f"| {_cell(rec.relative_path)} | {rec.size_bytes / 1_048_576:.2f} | {pages} | {low} | "
            f"{_cell('; '.join(notes))} |"
        )
    return "\n".join(lines) + "\n"


def main(
    manuals_dir: Path = DEFAULT_MANUALS_DIR,
    corpus_file: Path = DEFAULT_CORPUS_FILE,
    output: Path = DEFAULT_OUTPUT,
    min_chars: int = DEFAULT_MIN_CHARS,
) -> Path:
    records = scan_directory(manuals_dir)
    rows = build_rows(records, manuals_dir, min_chars)
    checks = check_pilot(load_pilot(corpus_file), records)
    text = render_markdown(rows, find_duplicates(records), checks, min_chars)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8", newline="\n")
    return output


if __name__ == "__main__":
    print(f"Informe escrito en {main()}")

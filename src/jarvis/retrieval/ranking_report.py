"""Muestra rankings reales de padres sobre el piloto y escribe `reports/recuperacion.md`.

Uso:  python -m jarvis.retrieval.ranking_report [--rerank]
Compara BM25 + RRF contra BM25 + RRF + re-ranking. NO incluye la vía densa: necesita embeddings
de un proveedor externo, que todavía no está aprobado en config/corpus.yaml ni tiene clave.
Las consultas son de demostración y no llevan resultado esperado. Sin marcas de tiempo.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from jarvis.contracts import QueryRequest
from jarvis.ingestion.chunk_store import FileChunkStore
from jarvis.retrieval.hybrid import HybridRetriever, RetrievalTrace
from jarvis.retrieval.lexical import LexicalIndex
from jarvis.retrieval.rerank import CrossEncoderReranker, Reranker
from jarvis.settings import REPO_ROOT, load_settings

DEFAULT_CHUNKS_DIR = REPO_ROOT / "data" / "staging" / "chunks"
DEFAULT_REPORT = REPO_ROOT / "reports" / "recuperacion.md"

DEMO_QUERIES: tuple[str, ...] = (
    "AT+QMTOPEN",
    "¿Qué hace AT+QMTOPEN?",
    "How do I open a connection to an MQTT broker?",
    "cómo configuro el modo de ahorro de energía PSM",
    "What must be configured before AT+QMTOPEN to use SSL?",
)


def _label(section: str, width: int = 60) -> str:
    last = section.split(" > ")[-1]
    return (last if len(last) <= width else last[: width - 1] + "…").replace("|", "\\|")


def render(
    rows: list[tuple[str, RetrievalTrace, RetrievalTrace | None]], with_rerank: bool, model: str
) -> str:
    lines = [
        "# Recuperación sobre el piloto: BM25 + RRF y re-ranking",
        "",
        "Generado por `python -m jarvis.retrieval.ranking_report"
        + (" --rerank`." if with_rerank else "`. Sin re-ranking en esta corrida."),
        "",
        "**Alcance.** Solo vía léxica (BM25) fusionada con RRF y, si se indica, re-ranking con "
        + (f"`{model}`." if with_rerank else "un cross-encoder."),
        "**Falta la vía densa** (embeddings): requiere clave y aprobación externa explícita del "
        "piloto. Por eso este informe todavía **no** muestra el «ranking antes» (solo denso) que pide "
        "la consigna en la Fase 2.",
        "Las consultas son de demostración y no tienen un resultado esperado fijado.",
        "",
    ]
    for query, plain, reranked in rows:
        lines += [f"## `{query}`", ""]
        ids = plain.identifiers or "ninguno"
        lines += [f"- Identificadores detectados: {ids}.",
                  f"- Padres rescatados por identificador exacto: {len(plain.rescued_parent_ids)}.", ""]
        header = "| # | BM25 + RRF |" + (" + re-ranking (score) |" if reranked else "")
        lines += [header, "|---:|---|" + ("---|" if reranked else "")]
        a = plain.result.selected_parents
        b = reranked.result.ranked_parents if reranked else []
        store_label = {p.parent_id: _label(p.section) for p in a}
        if reranked:
            store_label.update({p.parent_id: _label(p.section) for p in reranked.result.selected_parents})
        n = max(len(a), len(reranked.result.selected_parents) if reranked else 0)
        for i in range(n):
            left = _label(a[i].section) if i < len(a) else ""
            row = f"| {i + 1} | {left} |"
            if reranked:
                sel = reranked.result.selected_parents
                hit = reranked.result.ranked_parents[i] if i < len(b) else None
                right = f"{_label(sel[i].section)} ({hit.rerank_score:.2f})" if i < len(sel) and hit else ""
                row += f" {right} |"
            lines.append(row)
        lines.append("")
    lines += [
        "## Lectura honesta",
        "",
        "- Con un comando exacto en la consulta, la sección que lo define queda primera con BM25 y con re-ranking.",
        "- Las consultas en español contra manuales en inglés dependen de la vía densa: los términos no "
        "coinciden de forma léxica. El re-ranking corrige parte del orden, pero solo sobre candidatos que "
        "BM25 ya trajo.",
        "- Los scores del re-ranking no son probabilidades ni se comparan entre consultas.",
        "",
    ]
    return "\n".join(lines)


def main(
    chunks_dir: Path = DEFAULT_CHUNKS_DIR,
    report: Path = DEFAULT_REPORT,
    reranker: Reranker | None = None,
    queries: tuple[str, ...] = DEMO_QUERIES,
) -> Path:
    settings = load_settings()
    store = FileChunkStore.from_directory(chunks_dir)
    children = store.all_children()
    lexical = LexicalIndex(children, k1=settings.retrieval.bm25_k1, b=settings.retrieval.bm25_b)
    common = dict(store=store, children=children, lexical=lexical, cfg=settings.retrieval,
                  index_version="pilot-local")
    plain = HybridRetriever(**common)
    reranked = HybridRetriever(**common, reranker=reranker) if reranker else None
    rows = []
    for q in queries:
        req = QueryRequest(query=q, request_id="demo")
        rows.append((q, plain.retrieve_with_trace(req), reranked.retrieve_with_trace(req) if reranked else None))
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render(rows, reranker is not None, settings.reranker.model),
                      encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rerank", action="store_true", help="aplica el cross-encoder (descarga ~2 GB la primera vez)")
    args = parser.parse_args()
    rr = None
    if args.rerank:
        cfg = load_settings().reranker
        rr = CrossEncoderReranker(cfg.model, cfg.device)
    print(f"Informe escrito en {main(reranker=rr)}")

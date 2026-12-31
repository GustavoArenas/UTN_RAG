"""Mide qué método de recuperación encuentra la sección que define cada comando AT (Fase 2).

Uso:  python -m jarvis.retrieval.identifier_probe [--rerank]
Etiqueta objetiva y mecánica: una sección «define» un comando si su TÍTULO lo nombra. No se eligen
consultas ni resultados a mano. Es una aproximación de relevancia: no mide preguntas conceptuales.
Compara solo denso, solo BM25, RRF (denso + BM25), RRF + rescate exacto y RRF + rescate + re-ranking.
Escribe `reports/recuperacion_identificadores.md` sin marcas de tiempo.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from jarvis.contracts import ChildHit, Parent, QueryRequest
from jarvis.ingestion.chunk_store import FileChunkStore
from jarvis.retrieval.dense import DenseIndex
from jarvis.retrieval.fusion import expand_to_parents
from jarvis.retrieval.hybrid import HybridRetriever
from jarvis.retrieval.lexical import LexicalIndex
from jarvis.retrieval.local_embedder import DEFAULT_MODEL, SentenceTransformerEmbedder
from jarvis.retrieval.rerank import CrossEncoderReranker
from jarvis.settings import REPO_ROOT, load_settings

DEFAULT_REPORT = REPO_ROOT / "reports" / "recuperacion_identificadores.md"
CUTOFF = 10  # se compara hasta la posición 10 en todos los métodos
TOP = 5  # padres que recibe el generador (retrieval.max_parents)

_COMMAND = re.compile(r"AT\+[A-Z][A-Z0-9]*")
_PART = re.compile(r"\s*\(parte \d+/\d+\)$")

FORMS: dict[str, str] = {"exacta": "{id}", "pregunta": "¿Qué hace {id}?"}
METHODS = ("denso", "bm25", "rrf", "rrf+rescate", "rrf+rescate+rerank")


@dataclass(frozen=True)
class Case:
    identifier: str
    relevant: frozenset[str]  # padres cuyo título nombra el comando


def defining_cases(parents: list[Parent]) -> list[Case]:
    found: dict[str, set[str]] = {}
    for parent in parents:
        title = _PART.sub("", parent.section.split(" > ")[-1])
        match = _COMMAND.search(title)
        if match:
            found.setdefault(match.group(0), set()).add(parent.parent_id)
    return [Case(i, frozenset(ids)) for i, ids in sorted(found.items())]


def first_rank(ranking: list[str], relevant: frozenset[str]) -> int | None:
    for position, pid in enumerate(ranking[:CUTOFF], start=1):
        if pid in relevant:
            return position
    return None


def _parents_of(hits: list[ChildHit]) -> list[str]:
    return [h.parent_id for h in expand_to_parents(hits, limit=max(len(hits), 1))] if hits else []


def summarize(ranks: list[int | None]) -> tuple[float, float, float]:
    n = len(ranks) or 1
    return (
        sum(r == 1 for r in ranks) / n,
        sum(r is not None and r <= TOP for r in ranks) / n,
        sum(1 / r for r in ranks if r) / n,
    )


def run(cases: list[Case], retrievers: dict[str, HybridRetriever]) -> dict[str, dict[str, list[int | None]]]:
    """ranks[forma][método] = lista de rangos (None = no apareció en el top 10), uno por caso."""
    ranks = {form: {m: [] for m in retrievers_methods(retrievers)} for form in FORMS}
    for case in cases:
        for form, template in FORMS.items():
            req = QueryRequest(query=template.format(id=case.identifier), request_id="probe")
            base = retrievers["rrf"].retrieve_with_trace(req).result
            ranks[form]["denso"].append(first_rank(_parents_of(base.ranked_dense), case.relevant))
            ranks[form]["bm25"].append(first_rank(_parents_of(base.ranked_lexical), case.relevant))
            ranks[form]["rrf"].append(
                first_rank([h.parent_id for h in base.ranked_parents], case.relevant)
            )
            for method in ("rrf+rescate", "rrf+rescate+rerank"):
                if method in retrievers:
                    res = retrievers[method].retrieve_with_trace(req).result
                    ranks[form][method].append(
                        first_rank([h.parent_id for h in res.ranked_parents], case.relevant)
                    )
    return ranks


def retrievers_methods(retrievers: dict[str, HybridRetriever]) -> list[str]:
    return ["denso", "bm25", "rrf", *[m for m in ("rrf+rescate", "rrf+rescate+rerank") if m in retrievers]]


def render(cases: list[Case], ranks: dict[str, dict[str, list[int | None]]], model: str, reranked: bool) -> str:
    lines = [
        "# Recuperación de comandos exactos: denso vs. BM25 vs. híbrido",
        "",
        "Generado por `python -m jarvis.retrieval.identifier_probe" + (" --rerank`." if reranked else "`."),
        "",
        f"- Casos: {len(cases)} comandos AT cuya sección los nombra en el título (etiqueta mecánica, "
        "una aproximación de relevancia).",
        f"- Vía densa: `{model}`, **local y provisoria** (ADR 0002). No predice los resultados de "
        "`gemini-embedding-001`.",
        f"- Se compara hasta la posición {CUTOFF}. Hit@1 y Hit@{TOP} son fracciones de casos; "
        "MRR@10 es el promedio de 1/posición (0 si no aparece).",
        "- `rrf+rescate` agrega la intervención de identificador exacto; está etiquetada y separada del RRF.",
        "",
    ]
    for form, template in FORMS.items():
        shown = template.replace("{id}", "<comando>")
        lines += [f"## Consulta «{shown}»", "", f"| método | Hit@1 | Hit@{TOP} | MRR@10 |", "|---|---:|---:|---:|"]
        for method in METHODS:
            if method in ranks[form] and ranks[form][method]:
                h1, h5, mrr = summarize(ranks[form][method])
                lines.append(f"| {method} | {h1:.2f} | {h5:.2f} | {mrr:.2f} |")
        lines.append("")

    lines += [f"## Comandos que el solo-denso deja atrás (pos. > {TOP} o ausente) y el híbrido recupera", ""]
    rows = []
    for form in FORMS:
        for i, case in enumerate(cases):
            d, r = ranks[form]["denso"][i], ranks[form]["rrf"][i]
            if (d is None or d > TOP) and r is not None and r <= TOP:
                rows.append((form, case.identifier, d, ranks[form]["bm25"][i], r))
    if rows:
        lines += ["| consulta | comando | denso | bm25 | rrf |", "|---|---|---:|---:|---:|"]
        fmt = lambda v: "-" if v is None else str(v)
        lines += [f"| {f} | `{c}` | {fmt(d)} | {fmt(b)} | {fmt(r)} |" for f, c, d, b, r in rows[:25]]
        if len(rows) > 25:
            lines.append(f"\n(Se muestran 25 de {len(rows)}.)")
    else:
        lines.append("Ninguno: en este corpus el denso no dejó atrás ningún comando que el híbrido recuperara.")
    lines += [
        "",
        "## Lectura honesta",
        "",
        "- **Sesgo a favor de BM25.** La etiqueta es el título de la sección, y ese mismo título está dentro "
        "del texto que indexa BM25. Que BM25 llegue a 1,00 en parte lo garantiza la forma de medir; no "
        "demuestra que sea mejor en general.",
        "- Una sección que explica un comando sin nombrarlo en el título no cuenta como relevante.",
        "- En este corpus el denso multilingüe ya recupera bien los comandos exactos, así que la diferencia "
        "con el híbrido es chica. La ventaja del híbrido hay que medirla con preguntas que no nombran el comando.",
        "- Son consultas de comando exacto. No miden preguntas conceptuales ni en español sin código.",
        "- El rescate exacto puede subir el resultado por construcción: se informa por separado.",
        "",
    ]
    return "\n".join(lines)


def main(
    chunks_dir: Path,
    dense_path: Path,
    report: Path = DEFAULT_REPORT,
    rerank: bool = False,
    model: str = DEFAULT_MODEL,
    progress: Callable[[str], None] = print,
) -> Path:
    settings = load_settings()
    store = FileChunkStore.from_directory(chunks_dir)
    children = store.all_children()
    embedder = SentenceTransformerEmbedder(model)
    dense = DenseIndex.load(dense_path, expected_fingerprint=embedder.fingerprint)
    lexical = LexicalIndex(children, k1=settings.retrieval.bm25_k1, b=settings.retrieval.bm25_b)
    common = dict(store=store, children=children, lexical=lexical, cfg=settings.retrieval,
                  index_version="pilot-local", dense=dense, embedder=embedder)
    retrievers = {
        "rrf": HybridRetriever(**common, exact_rescue=False),
        "rrf+rescate": HybridRetriever(**common, exact_rescue=True),
    }
    if rerank:
        rr = CrossEncoderReranker(settings.reranker.model, settings.reranker.device)
        retrievers["rrf+rescate+rerank"] = HybridRetriever(**common, exact_rescue=True, reranker=rr)
    cases = defining_cases(store.all_parents())
    progress(f"{len(cases)} comandos, métodos: {retrievers_methods(retrievers)}")
    ranks = run(cases, retrievers)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render(cases, ranks, model, rerank), encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    from jarvis.retrieval.dense_build import DEFAULT_CHUNKS_DIR, index_path

    parser = argparse.ArgumentParser()
    parser.add_argument("--rerank", action="store_true")
    args = parser.parse_args()
    print(f"Informe escrito en {main(DEFAULT_CHUNKS_DIR, index_path(DEFAULT_MODEL), rerank=args.rerank)}")

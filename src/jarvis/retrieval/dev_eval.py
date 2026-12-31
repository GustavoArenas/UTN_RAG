"""Evalúa la recuperación sobre preguntas naturales etiquetadas (`evaluation/retrieval_dev.jsonl`).

Uso:
  python -m jarvis.retrieval.dev_eval run --label base [--chunks DIR --dense NPZ] [--rerank]
  python -m jarvis.retrieval.dev_eval report

`run` guarda los rangos de cada pregunta en data/staging/eval/<label>.json (local). `report` junta
todas las corridas en `reports/recuperacion_preguntas.md`. Las preguntas se dividen en `dev` (para
ajustar) y `test` (para confirmar una vez). Es un conjunto de trabajo del integrante 1, no el dataset
final de evaluación (ese es del integrante 4). Las etiquetas son por título de sección.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from jarvis.contracts import Parent, QueryRequest
from jarvis.ingestion.chunk_store import FileChunkStore
from jarvis.retrieval.dense import DenseIndex
from jarvis.retrieval.dense_build import DEFAULT_CHUNKS_DIR, index_path
from jarvis.retrieval.hybrid import HybridRetriever
from jarvis.retrieval.identifier_probe import _parents_of, first_rank, summarize
from jarvis.retrieval.lexical import LexicalIndex
from jarvis.retrieval.local_embedder import DEFAULT_MODEL, SentenceTransformerEmbedder
from jarvis.retrieval.rerank import CrossEncoderReranker
from jarvis.settings import REPO_ROOT, load_settings

DATASET = REPO_ROOT / "evaluation" / "retrieval_dev.jsonl"
RUNS_DIR = REPO_ROOT / "data" / "staging" / "eval"
REPORT = REPO_ROOT / "reports" / "recuperacion_preguntas.md"
METHODS = ("denso", "bm25", "rrf", "rrf+rerank")


class LabelError(ValueError):
    """Una etiqueta no corresponde a ninguna sección: la pregunta no se puede evaluar."""


def load_dataset(path: Path = DATASET) -> list[dict]:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Hay ids de pregunta repetidos")
    return rows


def resolve_relevant(item: dict, parents: list[Parent]) -> frozenset[str]:
    """Padres cuya sección (último título) contiene el texto de la etiqueta. Sensible a mayúsculas."""
    found = {
        p.parent_id
        for label in item["relevant"]
        for p in parents
        if p.document_id == label["document_id"]
        and label["title_contains"] in " ".join(p.section.split(" > ")[-1].split())
    }
    if not found:
        raise LabelError(f"{item['id']}: ninguna sección coincide con {item['relevant']}")
    return frozenset(found)


def run_variant(
    label: str, chunks_dir: Path, dense_path: Path, rerank: bool, out_dir: Path = RUNS_DIR,
    dataset: Path = DATASET,
) -> Path:
    settings = load_settings()
    store = FileChunkStore.from_directory(chunks_dir)
    children = store.all_children()
    parents = store.all_parents()
    emb = SentenceTransformerEmbedder(DEFAULT_MODEL)
    dense = DenseIndex.load(dense_path, expected_fingerprint=emb.fingerprint)
    lexical = LexicalIndex(children, k1=settings.retrieval.bm25_k1, b=settings.retrieval.bm25_b)
    common = dict(store=store, children=children, lexical=lexical, cfg=settings.retrieval,
                  index_version=label, dense=dense, embedder=emb, exact_rescue=False)
    plain = HybridRetriever(**common)
    reranked = (
        HybridRetriever(**common, reranker=CrossEncoderReranker(settings.reranker.model, settings.reranker.device))
        if rerank else None
    )
    results = []
    for item in load_dataset(dataset):
        relevant = resolve_relevant(item, parents)
        req = QueryRequest(query=item["question"], request_id=item["id"])
        base = plain.retrieve(req)
        ranks = {
            "denso": first_rank(_parents_of(base.ranked_dense), relevant),
            "bm25": first_rank(_parents_of(base.ranked_lexical), relevant),
            "rrf": first_rank([h.parent_id for h in base.ranked_parents], relevant),
        }
        if reranked:
            res = reranked.retrieve(req)
            ranks["rrf+rerank"] = first_rank([h.parent_id for h in res.ranked_parents], relevant)
        results.append({"id": item["id"], "split": item["split"], "language": item["language"],
                        "question": item["question"], "n_relevant": len(relevant), "ranks": ranks})
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{label}.json"
    summary = {"label": label, "children": len(children), "parents": len(parents),
               "chunks_dir": chunks_dir.name, "results": results}
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return path


def _row(label: str, method: str, results: list[dict], split: str | None) -> str | None:
    ranks = [r["ranks"][method] for r in results if method in r["ranks"] and (split is None or r["split"] == split)]
    if not ranks:
        return None
    h1, h5, mrr = summarize(ranks)
    return f"| {label} | {method} | {len(ranks)} | {h1:.2f} | {h5:.2f} | {mrr:.2f} |"


def render(runs: list[dict]) -> str:
    lines = [
        "# Recuperación con preguntas naturales (conjunto de desarrollo)",
        "",
        "Generado por `python -m jarvis.retrieval.dev_eval report`. Local, sin marcas de tiempo.",
        "",
        "- Preguntas en español e inglés que **no nombran el comando**, etiquetadas por título de sección "
        "(`evaluation/retrieval_dev.jsonl`). Es un conjunto de trabajo del integrante 1 y no el dataset final.",
        "- `dev` sirve para ajustar. `test` se mira una vez, al final, para confirmar.",
        "- Vía densa: `BAAI/bge-m3`, local y provisoria (ADR 0002). Hit@1/Hit@5: fracción de preguntas; "
        "MRR@10: promedio de 1/posición.",
        "",
    ]
    for split in ("dev", "test", None):
        title = {"dev": "Desarrollo (dev)", "test": "Confirmación (test)", None: "Todas"}[split]
        lines += [f"## {title}", "", "| variante | método | preguntas | Hit@1 | Hit@5 | MRR@10 |", "|---|---|---:|---:|---:|---:|"]
        for run in runs:
            for method in METHODS:
                row = _row(f"{run['label']} ({run['children']} hijos)", method, run["results"], split)
                if row:
                    lines.append(row)
        lines.append("")
    base = runs[0]
    lines += [f"## Preguntas que no entran al top 5 en la variante `{base['label']}` (método rrf)", ""]
    misses = [r for r in base["results"] if not (r["ranks"].get("rrf") and r["ranks"]["rrf"] <= 5)]
    lines += [f"- `{r['id']}` ({r['split']}, {r['language']}): {r['question']}" for r in misses] or ["Ninguna."]
    lines.append("")
    return "\n".join(lines)


def build_report(runs_dir: Path = RUNS_DIR, report: Path = REPORT) -> Path:
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(runs_dir.glob("*.json"))]
    if not runs:
        raise FileNotFoundError(f"No hay corridas en {runs_dir}; ejecutar `run` primero")
    runs.sort(key=lambda r: (r["label"] != "base", r["label"]))
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render(runs), encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run")
    run.add_argument("--label", required=True)
    run.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_DIR)
    run.add_argument("--dense", type=Path, default=None)
    run.add_argument("--rerank", action="store_true")
    sub.add_parser("report")
    args = parser.parse_args()
    if args.cmd == "run":
        print(f"Corrida guardada en {run_variant(args.label, args.chunks, args.dense or index_path(DEFAULT_MODEL), args.rerank)}")
    else:
        print(f"Informe escrito en {build_report()}")

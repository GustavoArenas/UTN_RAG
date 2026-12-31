"""Retriever híbrido: denso + BM25 → RRF → padres → re-ranking (AGENTS.md 8 y 9).

Cumple la interfaz `Retriever` de contracts.py. Las dependencias se inyectan; no hay red ni carga
de modelos al importar. Si no se da un índice denso, solo corre la vía léxica y se registra así.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from jarvis.contracts import (
    Child,
    ChildHit,
    ParentHit,
    ParentRepository,
    QueryRequest,
    RetrievalResult,
)
from jarvis.retrieval.dense import DenseIndex, EmbeddingProvider
from jarvis.retrieval.exact import ExactMatch, find_exact_matches, query_identifiers
from jarvis.retrieval.fusion import expand_to_parents, rrf_fuse
from jarvis.retrieval.lexical import LexicalIndex, UnsupportedFilterError
from jarvis.retrieval.rerank import Reranker, apply_rerank
from jarvis.settings import RetrievalConfig


@dataclass(frozen=True)
class RetrievalTrace:
    """El resultado más lo que el contrato no lleva: el rescate por identificador, etiquetado."""

    result: RetrievalResult
    identifiers: list[str] = field(default_factory=list)
    exact_matches: list[ExactMatch] = field(default_factory=list)
    rescued_parent_ids: list[str] = field(default_factory=list)  # padres que entraron solo por la vía exacta


class HybridRetriever:
    def __init__(
        self,
        *,
        store: ParentRepository,
        children: list[Child],
        lexical: LexicalIndex,
        cfg: RetrievalConfig,
        index_version: str,
        dense: DenseIndex | None = None,
        embedder: EmbeddingProvider | None = None,
        reranker: Reranker | None = None,
        exact_rescue: bool = True,
    ) -> None:
        if (dense is None) != (embedder is None):
            raise ValueError("dense y embedder se dan juntos o ninguno de los dos")
        if not index_version:
            raise ValueError("index_version no puede estar vacío")
        self._store, self._children, self._lexical = store, children, lexical
        self._cfg, self._index_version = cfg, index_version
        self._dense, self._embedder, self._reranker = dense, embedder, reranker
        self._exact_rescue = exact_rescue  # intervención etiquetada: se puede apagar para medir sin ella

    # -- filtros ---------------------------------------------------------------------------
    def _allowed(self, request: QueryRequest) -> set[str] | None:
        f = request.filters
        unsupported = [
            name for name in ("manufacturer", "document_type") if getattr(f, name) is not None
        ] + (["device_models"] if f.device_models else [])
        if unsupported:
            # Los hijos todavía no llevan estos metadatos verificados: no se simula el filtro.
            raise UnsupportedFilterError(f"Filtros no soportados por el índice actual: {unsupported}")
        if f.version is None:
            return None
        return {c.child_id for c in self._children if c.metadata.get("version") == f.version}

    # -- recuperación ----------------------------------------------------------------------
    def retrieve(self, request: QueryRequest) -> RetrievalResult:
        return self.retrieve_with_trace(request).result

    def retrieve_with_trace(self, request: QueryRequest) -> RetrievalTrace:
        timings: dict[str, float] = {}
        allowed = self._allowed(request)
        if allowed is not None and not allowed:  # filtro sin documentos: vacío, no se amplía
            return RetrievalTrace(RetrievalResult(index_version=self._index_version, timings=timings))

        t = time.perf_counter()
        dense_hits: list[ChildHit] = []
        if self._dense is not None and self._embedder is not None:
            dense_hits = self._dense.search(
                self._embedder.embed_query(request.query), self._cfg.dense_top_k, allowed
            )
        timings["dense_ms"] = (time.perf_counter() - t) * 1000

        t = time.perf_counter()
        lexical_hits = self._lexical.search(request.query, self._cfg.lexical_top_k, allowed)
        timings["lexical_ms"] = (time.perf_counter() - t) * 1000

        fused = rrf_fuse([dense_hits, lexical_hits], self._cfg.rrf_constant)
        candidates = expand_to_parents(fused, self._cfg.rerank_candidates)

        # Rescate: padres que DEFINEN un comando citado en la consulta y no están entre los candidatos.
        identifiers = query_identifiers(request.query)
        scope = self._children if allowed is None else [c for c in self._children if c.child_id in allowed]
        matches = find_exact_matches(identifiers, scope)
        in_set = {h.parent_id for h in candidates}
        rescued: list[str] = []
        for m in matches if self._exact_rescue else []:
            if m.kind == "definition" and m.parent_id not in in_set and m.parent_id not in rescued:
                rescued.append(m.parent_id)
        if rescued:
            keep = max(0, self._cfg.rerank_candidates - len(rescued))
            candidates = candidates[:keep]
            base = len(candidates)
            candidates += [
                ParentHit(
                    parent_id=pid,
                    matched_child_ids=[m.child_id for m in matches if m.parent_id == pid],
                    fused_rank=base + n, rank=base + n,
                )
                for n, pid in enumerate(rescued, start=1)
            ]

        t = time.perf_counter()
        parents = {p.parent_id: p for p in self._store.get_many([h.parent_id for h in candidates])}
        ranked = (
            apply_rerank(request.query, candidates, parents, self._reranker)
            if self._reranker is not None and candidates
            else candidates
        )
        timings["rerank_ms"] = (time.perf_counter() - t) * 1000

        selected = ranked[: self._cfg.max_parents]
        result = RetrievalResult(
            ranked_dense=dense_hits, ranked_lexical=lexical_hits, ranked_fused=fused,
            ranked_parents=ranked, selected_parent_ids=[h.parent_id for h in selected],
            selected_parents=[parents[h.parent_id] for h in selected],
            timings=timings, index_version=self._index_version,
        )
        return RetrievalTrace(result, identifiers, matches, rescued)

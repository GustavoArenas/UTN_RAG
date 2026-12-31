"""Re-ranking de padres con un cross-encoder (AGENTS.md 9).

`Reranker` es la interfaz que usa el retriever. `CrossEncoderReranker` es el adaptador de
`BAAI/bge-reranker-v2-m3`: importa la librería recién al construirse (no al importar el módulo)
y descarga el modelo la primera vez. El score no es una probabilidad y no se compara entre consultas.
"""

from __future__ import annotations

from typing import Protocol

from jarvis.contracts import Parent, ParentHit


class RerankError(Exception):
    """El reranker falló o devolvió una cantidad de scores distinta a la de padres."""


class Reranker(Protocol):
    def score(self, query: str, parents: list[Parent]) -> list[float]: ...


def apply_rerank(
    query: str, candidates: list[ParentHit], parents: dict[str, Parent], reranker: Reranker
) -> list[ParentHit]:
    """Reordena por score descendente; empates por el orden previo (rango fusionado) y luego por ID."""
    ordered = sorted(candidates, key=lambda h: h.fused_rank)
    scores = reranker.score(query, [parents[h.parent_id] for h in ordered])
    if len(scores) != len(ordered):
        raise RerankError(f"El reranker devolvió {len(scores)} scores para {len(ordered)} padres")
    ranked = sorted(zip(ordered, scores), key=lambda pair: (-pair[1], pair[0].fused_rank, pair[0].parent_id))
    return [
        hit.model_copy(update={"rerank_score": float(score), "rank": rank})
        for rank, (hit, score) in enumerate(ranked, start=1)
    ]


class CrossEncoderReranker:
    """Adaptador de sentence-transformers. Carga diferida: no hay descargas al importar."""

    def __init__(self, model_name: str, device: str, max_length: int = 512) -> None:
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:  # falla clara, no un resultado vacío
            raise RerankError(
                "Falta sentence-transformers para usar el cross-encoder (extra 'rag' de pyproject)"
            ) from exc
        self._model = CrossEncoder(model_name, device=device, max_length=max_length)
        self.model_name = model_name

    def score(self, query: str, parents: list[Parent]) -> list[float]:
        if not parents:
            return []
        try:
            raw = self._model.predict([(query, p.text) for p in parents])
        except Exception as exc:
            raise RerankError(f"Falló el cross-encoder: {exc}") from exc
        return [float(s) for s in raw]

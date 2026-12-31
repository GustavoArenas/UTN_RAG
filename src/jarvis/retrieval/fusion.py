"""Fusión RRF de rankings de hijos y expansión a padres (AGENTS.md 8)."""

from __future__ import annotations

from jarvis.contracts import ChildHit, ParentHit


def rrf_fuse(rankings: list[list[ChildHit]], rrf_constant: int) -> list[ChildHit]:
    """Reciprocal Rank Fusion: suma 1/(k+rank) por lista; un ausente aporta cero.

    No mezcla scores crudos (coseno y BM25 no son comparables). Cada ID cuenta una vez por lista.
    Empates por child_id. Las posiciones de salida empiezan en 1.
    """
    if rrf_constant <= 0:
        raise ValueError("rrf_constant debe ser positivo")
    scores: dict[str, float] = {}
    parent_of: dict[str, str] = {}
    for ranking in rankings:
        seen: set[str] = set()
        for position, hit in enumerate(sorted(ranking, key=lambda h: h.rank), start=1):
            if hit.child_id in seen:
                continue
            seen.add(hit.child_id)
            scores[hit.child_id] = scores.get(hit.child_id, 0.0) + 1.0 / (rrf_constant + position)
            parent_of[hit.child_id] = hit.parent_id
    ordered = sorted(scores, key=lambda cid: (-scores[cid], cid))
    return [
        ChildHit(
            child_id=cid, parent_id=parent_of[cid], rank=rank, score=scores[cid],
            retrieval_method="fused",
        )
        for rank, cid in enumerate(ordered, start=1)
    ]


def expand_to_parents(fused: list[ChildHit], limit: int) -> list[ParentHit]:
    """Un padre por cada grupo de hijos, ordenado por el mejor rango de sus hijos."""
    if limit <= 0:
        raise ValueError("limit debe ser positivo")
    matched: dict[str, list[str]] = {}
    for hit in sorted(fused, key=lambda h: h.rank):
        matched.setdefault(hit.parent_id, []).append(hit.child_id)
    return [
        ParentHit(parent_id=pid, matched_child_ids=children, fused_rank=rank, rank=rank)
        for rank, (pid, children) in enumerate(list(matched.items())[:limit], start=1)
    ]

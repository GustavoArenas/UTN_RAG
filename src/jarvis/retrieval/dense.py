"""Búsqueda densa sobre los hijos (AGENTS.md 7 y 7.1).

Define la interfaz `EmbeddingProvider` y un índice en memoria con coseno exacto (NumPy), que el
documento propone como baseline para un corpus chico. El adaptador real (Gemini) vive aparte y
todavía no existe: hace falta una clave y una aprobación externa explícita en config/corpus.yaml.

Reglas aplicadas a cada vector: dimensión exacta, valores finitos, norma positiva, normalización L2.
Nunca se rellena, recorta ni se sustituye por ceros.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np

from jarvis.contracts import Child, ChildHit

EMBEDDING_TEXT_VERSION = "1"


class EmbeddingError(Exception):
    """El proveedor devolvió un vector inválido o falló. No se reemplaza por ceros."""


class EmbeddingProvider(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


def build_embedding_text(child: Child) -> str:
    """Texto que se embebe: encabezado corto y determinístico + texto literal del hijo.

    El encabezado sale de metadatos verificados (título del manual, versión y sección); no se genera.
    El texto literal del hijo se guarda aparte y es el que se cita.
    """
    title = child.metadata.get("document_title", "")
    version = child.metadata.get("version", "")
    section = child.metadata.get("section", "")
    return f"{title} v{version} | {section}\n\n{child.text}"


def normalize_vector(vector: Sequence[float], dimensions: int) -> np.ndarray:
    arr = np.asarray(vector, dtype=np.float32)
    if arr.ndim != 1 or arr.shape[0] != dimensions:
        raise EmbeddingError(f"Dimensión inválida: se esperaba {dimensions}, llegó {arr.shape}")
    if not np.all(np.isfinite(arr)):
        raise EmbeddingError("El vector contiene valores no finitos")
    norm = float(np.linalg.norm(arr))
    if norm <= 0 or math.isnan(norm):
        raise EmbeddingError("El vector tiene norma cero")
    return arr / norm


class DenseIndex:
    def __init__(
        self, child_ids: list[str], parent_ids: list[str], vectors: np.ndarray, fingerprint: str = ""
    ) -> None:
        if not (len(child_ids) == len(parent_ids) == vectors.shape[0]):
            raise ValueError("child_ids, parent_ids y vectores deben tener la misma cantidad")
        if len(set(child_ids)) != len(child_ids):
            raise ValueError("Hay child_id duplicados")
        self._child_ids = child_ids
        self._parent_ids = parent_ids
        self._vectors = vectors.astype(np.float32, copy=False)
        self.dimensions = int(vectors.shape[1])
        # Huella del espacio vectorial (proveedor, modelo, dimensión, texto embebido). Vacía = sin declarar.
        self.fingerprint = fingerprint

    @classmethod
    def build(
        cls,
        children: Sequence[Child],
        embedder: EmbeddingProvider,
        dimensions: int,
        batch_size: int,
        fingerprint: str = "",
    ) -> DenseIndex:
        if not children:
            raise ValueError("No se puede indexar una lista vacía de hijos")
        if batch_size <= 0:
            raise ValueError("batch_size debe ser positivo")
        texts = [build_embedding_text(c) for c in children]
        vectors: list[np.ndarray] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            raw = embedder.embed_documents(batch)
            if len(raw) != len(batch):
                raise EmbeddingError(f"El proveedor devolvió {len(raw)} vectores para {len(batch)} textos")
            vectors.extend(normalize_vector(v, dimensions) for v in raw)
        return cls(
            [c.child_id for c in children], [c.parent_id for c in children], np.vstack(vectors),
            fingerprint=fingerprint,
        )

    def search(
        self, query_vector: Sequence[float], top_k: int, allowed: set[str] | None = None
    ) -> list[ChildHit]:
        if top_k <= 0:
            raise ValueError("top_k debe ser positivo")
        q = normalize_vector(query_vector, self.dimensions)
        scores = self._vectors @ q
        candidates = [
            (self._child_ids[i], self._parent_ids[i], float(scores[i]))
            for i in range(len(self._child_ids))
            if allowed is None or self._child_ids[i] in allowed
        ]
        candidates.sort(key=lambda t: (-t[2], t[0]))
        return [
            ChildHit(child_id=cid, parent_id=pid, rank=rank, score=score, retrieval_method="dense")
            for rank, (cid, pid, score) in enumerate(candidates[:top_k], start=1)
        ]

    def save(self, path: Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        np.savez(
            path, child_ids=np.array(self._child_ids), parent_ids=np.array(self._parent_ids),
            vectors=self._vectors, fingerprint=np.array(self.fingerprint),
        )

    @classmethod
    def load(cls, path: Path, expected_fingerprint: str | None = None) -> DenseIndex:
        """Si se da `expected_fingerprint`, un índice de otro espacio vectorial se rechaza."""
        with np.load(path, allow_pickle=False) as data:
            stored = str(data["fingerprint"]) if "fingerprint" in data.files else ""
            if expected_fingerprint is not None and stored != expected_fingerprint:
                raise EmbeddingError(
                    f"El índice fue construido con otro modelo o configuración "
                    f"(huella {stored or 'ausente'}, se esperaba {expected_fingerprint}); hay que reindexar."
                )
            return cls(list(data["child_ids"]), list(data["parent_ids"]), data["vectors"], stored)

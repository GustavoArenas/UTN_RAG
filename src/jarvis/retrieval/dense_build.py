"""Construye el índice denso local del piloto y lo guarda en `data/staging/dense/`.

Uso:  python -m jarvis.retrieval.dense_build
Embebe cada hijo con un modelo local (ver docs/decisions/0002-embeddings-locales-provisorio.md).
Nada sale de la máquina. El índice queda fuera de Git y lleva la huella de su espacio vectorial.
"""

from __future__ import annotations

import time
from pathlib import Path

from jarvis.ingestion.chunk_store import FileChunkStore
from jarvis.retrieval.dense import DenseIndex
from jarvis.retrieval.local_embedder import DEFAULT_MODEL, SentenceTransformerEmbedder
from jarvis.settings import REPO_ROOT

DEFAULT_CHUNKS_DIR = REPO_ROOT / "data" / "staging" / "chunks"
DEFAULT_DENSE_DIR = REPO_ROOT / "data" / "staging" / "dense"
BATCH_SIZE = 8


def index_path(model_name: str, directory: Path = DEFAULT_DENSE_DIR) -> Path:
    return directory / f"{model_name.replace('/', '__')}.npz"


def build(
    chunks_dir: Path = DEFAULT_CHUNKS_DIR,
    model_name: str = DEFAULT_MODEL,
    out_dir: Path = DEFAULT_DENSE_DIR,
) -> Path:
    children = FileChunkStore.from_directory(chunks_dir).all_children()
    embedder = SentenceTransformerEmbedder(model_name)
    started = time.time()
    index = DenseIndex.build(
        children, embedder, embedder.dimensions, BATCH_SIZE, fingerprint=embedder.fingerprint
    )
    path = index_path(model_name, out_dir)
    index.save(path)
    print(f"{len(children)} hijos, {embedder.dimensions} dimensiones, {time.time() - started:.0f} s")
    return path


if __name__ == "__main__":
    print(f"Índice guardado en {build()}")

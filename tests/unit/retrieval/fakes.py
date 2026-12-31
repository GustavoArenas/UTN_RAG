"""SOLO PARA PRUEBAS. Corpus sintético y dobles de prueba; no son datos ni modelos reales."""

from __future__ import annotations

import hashlib

import numpy as np

from jarvis.contracts import Child, Parent
from jarvis.ingestion.chunk_store import FileChunkStore
from jarvis.retrieval.lexical import tokenize
from jarvis.settings import RetrievalConfig

DIM = 64
CFG = RetrievalConfig(
    dense_top_k=5, lexical_top_k=5, bm25_k1=1.5, bm25_b=0.75,
    rrf_constant=60, rerank_candidates=4, max_parents=2,
)


class HashingEmbedder:
    """Embedding determinista por bolsa de tokens. No tiene semántica: sirve para probar la mecánica."""

    def _vec(self, text: str) -> list[float]:
        v = np.zeros(DIM, dtype=np.float32)
        for tok in tokenize(text):
            v[int(hashlib.md5(tok.encode()).hexdigest(), 16) % DIM] += 1.0
        return v.tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


class KeywordReranker:
    """Puntúa por cuántas palabras de la consulta aparecen en el padre. Solo para pruebas."""

    def score(self, query: str, parents: list[Parent]) -> list[float]:
        q = set(tokenize(query))
        return [float(len(q & set(tokenize(p.text)))) for p in parents]


def make_corpus() -> tuple[list[Parent], list[Child]]:
    """Dos padres del mismo tema (MQTT), uno que define AT+QMTOPEN y otro que solo lo menciona."""
    specs = [
        ("p-open", "3.3.2 AT+QMTOPEN Abre una conexion de red MQTT",
         "Abre la conexion de red del cliente MQTT hacia el servidor. AT+QMTOPEN requiere host y puerto."),
        ("p-conn", "3.3.3 AT+QMTCONN Conecta el cliente al servidor",
         "Conecta el cliente MQTT con el broker. Antes se debe ejecutar AT+QMTOPEN para abrir la red."),
        ("p-psm", "2.3.1 AT+CPSMS Modo de ahorro de energia",
         "Configura el modo de ahorro de energia PSM del modulo con los temporizadores T3324 y T3412."),
        ("p-pub", "3.3.8 AT+QMTPUB Publica mensajes",
         "Publica un mensaje en un topico del broker una vez establecida la conexion."),
    ]
    parents, children = [], []
    for n, (pid, section, text) in enumerate(specs, start=1):
        full = f"{section}\n\n{text}"
        parents.append(Parent(parent_id=pid, document_id="doc", section=section, page_start=n,
                              page_end=n, text=full, version="1.2", token_count=len(full) // 4))
        ids = sorted({w for w in full.replace(".", " ").split() if w.startswith("AT+")})
        children.append(Child(child_id=f"{pid}:c0", parent_id=pid, document_id="doc", text=full,
                              page_start=n, page_end=n, position=0, identifiers=ids,
                              metadata={"section": section, "document_title": "Manual sintetico",
                                        "version": "1.2"}))
    return parents, children


def make_store(parents: list[Parent], children: list[Child]) -> FileChunkStore:
    return FileChunkStore(parents, children)

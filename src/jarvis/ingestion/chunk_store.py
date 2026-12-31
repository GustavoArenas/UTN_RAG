"""Persistencia local de padres e hijos en archivos JSON (carpeta de staging, ignorada por Git).

NO reemplaza al repositorio SQLite del integrante 2 (AGENTS.md 4.1): es un almacén en archivo que
cumple la interfaz `ParentRepository` mientras ese módulo no tenga las tablas documentales.
Sirve como fuente de la recuperación léxica y de las pruebas. Cuando I2 entregue `parents` y `children`
en SQLite, el consumidor cambia de implementación sin tocar su código.
"""

from __future__ import annotations

import json
from pathlib import Path

from jarvis.contracts import Child, Parent
from jarvis.ingestion.chunking import ChunkedDocument


class UnknownParentError(KeyError):
    """Se pidió un parent_id que el almacén no tiene. No se reemplaza por un resultado vacío."""


def write_chunked(doc: ChunkedDocument, directory: Path) -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{doc.document_id}.json"
    payload = {
        "document_id": doc.document_id,
        "version": doc.version,
        "parents": [p.model_dump(mode="json") for p in doc.parents],
        "children": [c.model_dump(mode="json") for c in doc.children],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return path


class FileChunkStore:
    """Implementa `ParentRepository.get_many` sobre los JSON generados por `write_chunked`."""

    def __init__(self, parents: list[Parent], children: list[Child]) -> None:
        self._parents = {p.parent_id: p for p in parents}
        if len(self._parents) != len(parents):
            raise ValueError("Hay parent_id duplicados en el almacén")
        self._children = {c.child_id: c for c in children}
        if len(self._children) != len(children):
            raise ValueError("Hay child_id duplicados en el almacén")
        orphans = [c.child_id for c in children if c.parent_id not in self._parents]
        if orphans:
            raise ValueError(f"Hijos sin padre: {orphans[:3]}")

    @classmethod
    def from_directory(cls, directory: Path) -> FileChunkStore:
        parents: list[Parent] = []
        children: list[Child] = []
        files = sorted(Path(directory).glob("*.json"))
        if not files:
            raise FileNotFoundError(f"No hay chunks en {directory}; ejecutar el chunking primero")
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            parents += [Parent.model_validate(p) for p in data["parents"]]
            children += [Child.model_validate(c) for c in data["children"]]
        return cls(parents, children)

    def get_many(self, parent_ids: list[str]) -> list[Parent]:
        """Devuelve los padres en el orden pedido, cada ID una vez. Falla si falta alguno."""
        ordered = list(dict.fromkeys(parent_ids))
        missing = [i for i in ordered if i not in self._parents]
        if missing:
            raise UnknownParentError(f"parent_id inexistente: {missing}")
        return [self._parents[i] for i in ordered]

    def get_child(self, child_id: str) -> Child:
        return self._children[child_id]

    def all_parents(self) -> list[Parent]:
        return list(self._parents.values())

    def all_children(self) -> list[Child]:
        """Orden estable: el de carga (documento, luego posición)."""
        return list(self._children.values())

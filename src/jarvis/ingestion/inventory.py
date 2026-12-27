"""Inventario local de documentos fuente (AGENTS.md 6.2 y 6.5).

Calcula SHA-256, tamaño y tipo detectado por contenido, y agrupa duplicados exactos.
Solo lee archivos locales: no hace llamadas de red ni envía contenido a proveedores.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

_CHUNK = 1024 * 1024

# Firmas de archivo (magic bytes). El tipo se decide por contenido, no por extensión.
_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"%PDF-", "pdf"),
    (b"PK\x03\x04", "zip_container"),  # DOCX, PPTX, XLSX y ZIP comparten esta firma
)


@dataclass(frozen=True)
class FileRecord:
    relative_path: str  # POSIX, relativo a la raíz escaneada
    size_bytes: int
    sha256: str
    extension: str  # en minúsculas, sin punto
    detected_type: str  # "pdf", "zip_container" o "unknown"


@dataclass(frozen=True)
class DuplicateGroup:
    sha256: str
    canonical: str  # primera ruta en orden alfabético estable
    aliases: tuple[str, ...]  # el resto de rutas con el mismo contenido


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def detect_type(path: Path) -> str:
    with path.open("rb") as fh:
        head = fh.read(8)
    for signature, name in _SIGNATURES:
        if head.startswith(signature):
            return name
    return "unknown"


def scan_directory(root: Path) -> list[FileRecord]:
    """Recorre `root` y devuelve un registro por archivo, ordenado por ruta relativa.

    Ignora enlaces simbólicos (AGENTS.md 6.2) y no entra en carpetas ocultas.
    """
    root = Path(root)
    if not root.is_dir():
        raise NotADirectoryError(f"No existe la carpeta de documentos: {root}")

    records: list[FileRecord] = []
    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue
        relative = path.relative_to(root)
        if any(part.startswith(".") for part in relative.parts):
            continue
        records.append(
            FileRecord(
                relative_path=relative.as_posix(),
                size_bytes=path.stat().st_size,
                sha256=sha256_of(path),
                extension=path.suffix.lstrip(".").lower(),
                detected_type=detect_type(path),
            )
        )
    records.sort(key=lambda r: r.relative_path)
    return records


def find_duplicates(records: list[FileRecord]) -> list[DuplicateGroup]:
    """Agrupa archivos con bytes idénticos. La copia canónica es la primera por orden de ruta."""
    by_hash: dict[str, list[str]] = {}
    for record in records:
        by_hash.setdefault(record.sha256, []).append(record.relative_path)

    groups: list[DuplicateGroup] = []
    for digest, paths in by_hash.items():
        if len(paths) < 2:
            continue
        ordered = sorted(paths)
        groups.append(
            DuplicateGroup(sha256=digest, canonical=ordered[0], aliases=tuple(ordered[1:]))
        )
    groups.sort(key=lambda g: g.canonical)
    return groups

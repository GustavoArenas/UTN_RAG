"""Aplicación ordenada de las migraciones SQL de `sql/`.

La versión del esquema se guarda en `PRAGMA user_version`, no en una tabla, para mantener las cinco tablas
acordadas. Los archivos se llaman `NNNN_descripcion.sql`; cada uno se aplica en una transacción.
La carpeta se llama `sql` (y no `migrations`) para que la ruta completa quede por debajo de los 260
caracteres de Windows en este repositorio.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent / "sql"
_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")


class MigrationError(Exception):
    """Una migración es inválida o falló al aplicarse."""


def list_migrations(directory: Path = MIGRATIONS_DIR) -> list[tuple[int, Path]]:
    """Devuelve (versión, archivo) ordenado por versión. Rechaza nombres inválidos o versiones repetidas."""
    found: dict[int, Path] = {}
    for path in sorted(directory.glob("*.sql")):
        match = _NAME.match(path.name)
        if not match:
            raise MigrationError(f"Nombre de migración inválido: {path.name} (usar NNNN_descripcion.sql)")
        version = int(match.group(1))
        if version in found:
            raise MigrationError(f"Versión de migración repetida: {version:04d}")
        found[version] = path
    return sorted(found.items())


def current_version(conn: sqlite3.Connection) -> int:
    return int(conn.execute("PRAGMA user_version").fetchone()[0])


def apply_migrations(conn: sqlite3.Connection, directory: Path = MIGRATIONS_DIR) -> list[str]:
    """Aplica las migraciones pendientes y devuelve los nombres de las aplicadas."""
    applied: list[str] = []
    for version, path in list_migrations(directory):
        if version <= current_version(conn):
            continue
        sql = path.read_text(encoding="utf-8")
        try:
            conn.executescript(f"BEGIN;\n{sql}\nPRAGMA user_version = {version};\nCOMMIT;")
        except sqlite3.Error as exc:
            if conn.in_transaction:
                conn.rollback()
            raise MigrationError(f"Falló la migración {path.name}: {exc}") from exc
        applied.append(path.name)
    return applied

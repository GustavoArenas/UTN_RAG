"""Conexiones a la base operativa SQLite (`data/jarvis.sqlite`).

No abre conexiones al importar el módulo (AGENTS.md 2.3). La conexión de solo lectura es la que deben usar
las herramientas SQL del agente: SQLite la abre con `mode=ro` y además se activa `PRAGMA query_only`.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from jarvis.settings import REPO_ROOT

DEFAULT_DB_PATH = REPO_ROOT / "data" / "jarvis.sqlite"


class DatabaseNotFoundError(Exception):
    """La base SQLite no existe (ejecutar `python -m jarvis.database.build`)."""


def connect(db_path: Path | str | None = None, *, read_only: bool = False) -> sqlite3.Connection:
    """Abre una conexión con claves foráneas activas y filas accesibles por nombre de columna.

    Con ``read_only=True`` la base se abre en modo solo lectura y falla si no existe, en lugar de crearla.
    """
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    if read_only:
        if not path.is_file():
            raise DatabaseNotFoundError(f"No existe la base de datos: {path}")
        conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        conn.execute("PRAGMA query_only = ON")
    else:
        conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

"""Controles de seguridad de la base operativa para las herramientas del agente.

Capas de defensa (ninguna depende de que el LLM "se porte bien"):
1. No hay SQL libre: solo plantillas fijas de `queries.py` con parámetros nombrados.
2. `ensure_select_only` comprueba que cada sentencia sea un único `SELECT` sin palabras de escritura o DDL.
3. `open_agent_connection` abre la base con `mode=ro`, `PRAGMA query_only` y un *authorizer* de SQLite que solo
   admite lecturas: cualquier INSERT/UPDATE/DELETE/DDL/PRAGMA/ATTACH se deniega aunque llegara a ejecutarse.
4. `query_timeout` aborta consultas que excedan un tiempo máximo; `MAX_ROWS` acota las filas leídas.
"""

from __future__ import annotations

import re
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from jarvis.database.connection import connect

QUERY_TIMEOUT_SECONDS = 5.0
MAX_ROWS = 1000

# Códigos de acción de SQLite permitidos: SELECT, READ (columnas), FUNCTION y RECURSIVE (CTE).
_ALLOWED_ACTIONS = frozenset({21, 20, 31, 33})

_FORBIDDEN_WORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|PRAGMA|REPLACE|VACUUM|REINDEX|ANALYZE|"
    r"BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE)\b",
    re.IGNORECASE,
)
_COMMENTS = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)
_STRING_LITERALS = re.compile(r"'(?:[^']|'')*'")


class SecurityError(Exception):
    """Operación rechazada por una política de seguridad."""


def ensure_select_only(sql: str) -> None:
    """Acepta únicamente una sentencia `SELECT` (o `WITH ... SELECT`) sin palabras de escritura ni DDL."""
    cleaned = _STRING_LITERALS.sub("''", _COMMENTS.sub(" ", sql)).strip()
    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        raise SecurityError("Solo se permiten consultas SELECT")
    if ";" in cleaned.rstrip().rstrip(";"):
        raise SecurityError("No se permiten varias sentencias")
    match = _FORBIDDEN_WORDS.search(cleaned)
    if match:
        raise SecurityError(f"Palabra no permitida en la consulta: {match.group(1).upper()}")


def is_read_only(conn: sqlite3.Connection) -> bool:
    return bool(conn.execute("PRAGMA query_only").fetchone()[0])


def require_read_only(conn: sqlite3.Connection) -> None:
    """Rechaza conexiones que permitirían escribir. Las herramientas del agente solo aceptan conexiones de lectura."""
    if not is_read_only(conn):
        raise SecurityError("La conexión debe ser de solo lectura (connect(read_only=True))")


_ACTION_PRAGMA = 19


def _authorizer(action: int, arg1: str | None = None, arg2: str | None = None, *_: object) -> int:
    if action in _ALLOWED_ACTIONS:
        return sqlite3.SQLITE_OK
    # Único PRAGMA permitido: *leer* query_only (sin argumento), para poder comprobar que la conexión es de lectura.
    if action == _ACTION_PRAGMA and (arg1 or "").lower() == "query_only" and arg2 is None:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def open_agent_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Conexión para las herramientas del agente: solo lectura, con authorizer que deniega todo menos lecturas."""
    conn = connect(db_path, read_only=True)
    conn.set_authorizer(_authorizer)
    return conn


@contextmanager
def query_timeout(conn: sqlite3.Connection, seconds: float = QUERY_TIMEOUT_SECONDS) -> Iterator[None]:
    """Interrumpe las consultas de `conn` que superen `seconds` (lanza `sqlite3.OperationalError: interrupted`)."""
    deadline = time.monotonic() + seconds
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    try:
        yield
    finally:
        conn.set_progress_handler(None, 0)

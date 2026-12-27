"""Fixtures de las pruebas del módulo SQL (I2). Sin red ni claves: la base se construye en un directorio temporal
desde las migraciones y el seed sintético; nunca se toca `data/jarvis.sqlite`."""

from __future__ import annotations

import copy
import hashlib
import sqlite3
from pathlib import Path

import pytest

from jarvis.database.build import build_database
from jarvis.database.connection import connect
from jarvis.database.migrate import apply_migrations
from jarvis.database.security import open_agent_connection
from jarvis.database.seed import load_seed


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="session")
def db_path(tmp_path_factory) -> Path:
    """Base completa (esquema + seed) en un archivo temporal. Al terminar la sesión se comprueba que ninguna
    prueba la modificó."""
    path = tmp_path_factory.mktemp("jarvis_db") / "jarvis_test.sqlite"
    build_database(path)
    before = _sha256(path)
    yield path
    assert _sha256(path) == before, "Alguna prueba modificó la base de solo lectura"


@pytest.fixture
def conn(db_path: Path):
    """Conexión como la del agente: solo lectura y con authorizer."""
    connection = open_agent_connection(db_path)
    yield connection
    connection.close()


@pytest.fixture
def ro_conn(db_path: Path):
    """Conexión de solo lectura sin authorizer (la que devuelve `connect(read_only=True)`)."""
    connection = connect(db_path, read_only=True)
    yield connection
    connection.close()


@pytest.fixture
def mem_db():
    """Base en memoria, con esquema pero sin datos, para probar restricciones de escritura."""
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    apply_migrations(connection)
    yield connection
    connection.close()


@pytest.fixture
def seed():
    """Copia del seed real, modificable dentro de la prueba."""
    return copy.deepcopy(load_seed())

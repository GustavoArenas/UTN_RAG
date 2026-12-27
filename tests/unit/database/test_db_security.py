"""Bloqueo de operaciones no autorizadas (T12/T13): solo lectura, SELECT único, tiempo y filas máximas."""

from __future__ import annotations

import sqlite3
import time

import pytest

from jarvis.database import inventory_repository as repo
from jarvis.database import queries, security
from jarvis.database.connection import DatabaseNotFoundError, connect

WRITE_STATEMENTS = [
    "INSERT INTO fabricantes(nombre) VALUES ('X')",
    "UPDATE dispositivos SET estado = 'baja'",
    "DELETE FROM pruebas",
    "DROP TABLE incidentes",
    "CREATE TABLE intruso (a INTEGER)",
    "ALTER TABLE dispositivos ADD COLUMN x TEXT",
    "CREATE INDEX intruso_idx ON dispositivos (modelo)",
    "REPLACE INTO fabricantes(id_fabricante, nombre) VALUES (1, 'Otro')",
]


def _all_templates() -> list[str]:
    plain = [v for n, v in vars(queries).items() if isinstance(v, str) and n.isupper() and not n.startswith("_")]
    return [*plain, *queries.COUNT_DEVICES_BY.values(), *queries.THROUGHPUT_STATS_BY.values(), *queries.COUNT_INCIDENTS_BY.values()]


# --- Conexiones ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sql", WRITE_STATEMENTS)
def test_read_only_connection_blocks_writes(ro_conn, sql):
    with pytest.raises(sqlite3.Error):
        ro_conn.execute(sql)


@pytest.mark.parametrize(
    "sql",
    [*WRITE_STATEMENTS, "PRAGMA query_only = OFF", "PRAGMA foreign_keys = OFF", "ATTACH DATABASE ':memory:' AS otra", "VACUUM"],
)
def test_agent_connection_denies_everything_but_reads(conn, sql):
    with pytest.raises(sqlite3.Error):
        conn.execute(sql)


def test_agent_connection_still_reads(conn):
    assert conn.execute("SELECT COUNT(*) FROM dispositivos").fetchone()[0] == 20


def test_query_only_cannot_be_switched_off_on_the_agent_connection(conn):
    with pytest.raises(sqlite3.Error):
        conn.execute("PRAGMA query_only = OFF")
    assert security.is_read_only(conn)


def test_read_only_connection_requires_an_existing_file(tmp_path):
    with pytest.raises(DatabaseNotFoundError):
        connect(tmp_path / "no_existe.sqlite", read_only=True)
    assert not (tmp_path / "no_existe.sqlite").exists()       # no la crea


def test_require_read_only(db_path):
    writable = connect(db_path)
    try:
        assert security.is_read_only(writable) is False
        with pytest.raises(security.SecurityError):
            security.require_read_only(writable)
    finally:
        writable.close()


# --- Comprobador de SELECT ----------------------------------------------------------------------------------

def test_every_real_template_is_a_single_select():
    templates = _all_templates()
    assert len(templates) == 21
    for sql in templates:
        security.ensure_select_only(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM pruebas",
        "  insert into x values(1)",
        "UPDATE dispositivos SET estado = 'baja'",
        "DROP TABLE pruebas",
        "PRAGMA query_only = OFF",
        "ATTACH 'a' AS b",
        "SELECT 1; DROP TABLE pruebas",
        "SELECT 1 /* comentario */; DELETE FROM pruebas",
        "SELECT 1 UNION SELECT 2; PRAGMA x",
        "WITH x AS (SELECT 1) DELETE FROM pruebas",
        "SELECT 1; ATTACH 'a' AS b",
        "",
    ],
)
def test_ensure_select_only_rejects(sql):
    with pytest.raises(security.SecurityError):
        security.ensure_select_only(sql)


def test_forbidden_words_inside_literals_and_comments_are_not_false_positives():
    security.ensure_select_only("SELECT 'DELETE FROM x; DROP' AS texto -- DROP TABLE y")
    security.ensure_select_only("SELECT estado FROM incidentes WHERE descripcion = 'no se puede UPDATE'")


def test_run_refuses_non_select(conn):
    with pytest.raises(security.SecurityError):
        repo._run(conn, "DELETE FROM pruebas", {})


# --- Límites ------------------------------------------------------------------------------------------------

def test_query_timeout_interrupts_runaway_queries(conn):
    started = time.monotonic()
    with pytest.raises(sqlite3.OperationalError, match="interrupted"):
        with security.query_timeout(conn, 0.3):
            conn.execute("WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r) SELECT COUNT(*) FROM r").fetchall()
    assert time.monotonic() - started < 5


def test_query_timeout_does_not_affect_normal_queries(conn):
    with security.query_timeout(conn, 5):
        assert conn.execute("SELECT COUNT(*) FROM pruebas").fetchone()[0] == 39
    assert conn.execute("SELECT COUNT(*) FROM pruebas").fetchone()[0] == 39      # el handler se retira al salir


def test_row_cap(conn):
    rows = repo._run(conn, "WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r LIMIT 5000) SELECT x FROM r", {})
    assert len(rows) == security.MAX_ROWS


def test_data_is_untouched_after_hostile_calls(conn):
    for sql in WRITE_STATEMENTS:
        with pytest.raises(sqlite3.Error):
            conn.execute(sql)
    counts = conn.execute(
        "SELECT (SELECT COUNT(*) FROM fabricantes), (SELECT COUNT(*) FROM firmware), (SELECT COUNT(*) FROM dispositivos),"
        " (SELECT COUNT(*) FROM pruebas), (SELECT COUNT(*) FROM incidentes)"
    ).fetchone()
    assert tuple(counts) == (1, 2, 20, 39, 12)

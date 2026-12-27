"""Consultas de solo lectura sobre la base operativa (inventario, firmware, pruebas e incidentes).

Cada función recibe una conexión (ver `connection.connect(read_only=True)`), valida sus argumentos, ejecuta una
plantilla fija de `queries.py` con parámetros nombrados y devuelve listas de diccionarios con columnas en
castellano. Un filtro en `None` significa "sin filtro". Un parámetro inválido lanza `QueryError`.

Los esquemas Pydantic (`schemas.py`), los controles de seguridad (`security.py`) y las herramientas para el
agente (`tools.py`) se construyen sobre este módulo. Cada sentencia se comprueba con `ensure_select_only` y se
ejecuta con tiempo máximo y tope de filas.
"""

from __future__ import annotations

import sqlite3
from typing import Any, get_args

from jarvis.database import queries, schemas
from jarvis.database.security import MAX_ROWS, ensure_select_only, query_timeout

DEFAULT_LIMIT = 50
MAX_LIMIT = schemas.MAX_LIMIT
MAX_TEXT_LENGTH = schemas.MAX_TEXT_LENGTH

# Valores permitidos: se derivan de los esquemas (que reflejan las restricciones CHECK de sql/0001_inicial.sql).
DEVICE_STATES = frozenset(get_args(schemas.DeviceState))
TEST_RESULTS = frozenset(get_args(schemas.TestResult))
SEVERITIES = frozenset(get_args(schemas.Severity))
INCIDENT_STATES = frozenset(get_args(schemas.IncidentState))


class QueryError(ValueError):
    """Parámetro de consulta inválido."""


# --- Validación ---------------------------------------------------------------------------------------------

def _text(name: str, value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise QueryError(f"{name} debe ser texto")
    value = value.strip()
    if not value:
        raise QueryError(f"{name} no puede estar vacío")
    if len(value) > MAX_TEXT_LENGTH:
        raise QueryError(f"{name} supera {MAX_TEXT_LENGTH} caracteres")
    return value


def _choice(name: str, value: str | None, allowed: frozenset[str]) -> str | None:
    value = _text(name, value)
    if value is not None and value not in allowed:
        raise QueryError(f"{name} inválido: {value!r}. Valores permitidos: {', '.join(sorted(allowed))}")
    return value


def _id(name: str, value: int | None) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise QueryError(f"{name} debe ser un entero positivo")
    return value


def _limit(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_LIMIT:
        raise QueryError(f"limit debe ser un entero entre 1 y {MAX_LIMIT}")
    return value


def _number(name: str, value: float | None) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value < 0:
        raise QueryError(f"{name} debe ser un número mayor o igual a 0")
    return float(value)


def _group(name: str, value: str, allowed: dict[str, str]) -> str:
    if value not in allowed:
        raise QueryError(f"{name} inválido: {value!r}. Valores permitidos: {', '.join(sorted(allowed))}")
    return value


def _run(conn: sqlite3.Connection, sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    ensure_select_only(sql)  # defensa en profundidad: solo un SELECT, sin escritura ni DDL
    with query_timeout(conn):
        cursor = conn.execute(sql, params)
        columns = [c[0] for c in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchmany(MAX_ROWS)]


# --- Dispositivos -------------------------------------------------------------------------------------------

def _device_filters(fabricante, modelo, estado, tecnologia, ubicacion) -> dict[str, Any]:
    return {
        "fabricante": _text("fabricante", fabricante),
        "modelo": _text("modelo", modelo),
        "estado": _choice("estado", estado, DEVICE_STATES),
        "tecnologia": _text("tecnologia", tecnologia),
        "ubicacion": _text("ubicacion", ubicacion),
    }


def list_devices(
    conn: sqlite3.Connection,
    *,
    fabricante: str | None = None,
    modelo: str | None = None,
    estado: str | None = None,
    tecnologia: str | None = None,
    ubicacion: str | None = None,
    limit: int = DEFAULT_LIMIT,
) -> list[dict[str, Any]]:
    """Dispositivos filtrados por fabricante, modelo (exacto), estado, tecnología y/o ubicación."""
    params = _device_filters(fabricante, modelo, estado, tecnologia, ubicacion)
    params["limit"] = _limit(limit)
    return _run(conn, queries.LIST_DEVICES, params)


def count_devices(
    conn: sqlite3.Connection,
    *,
    fabricante: str | None = None,
    modelo: str | None = None,
    estado: str | None = None,
    tecnologia: str | None = None,
    ubicacion: str | None = None,
) -> int:
    """Cantidad de dispositivos que cumplen los filtros."""
    params = _device_filters(fabricante, modelo, estado, tecnologia, ubicacion)
    return _run(conn, queries.COUNT_DEVICES, params)[0]["cantidad"]


def count_devices_by(
    conn: sqlite3.Connection,
    group_by: str,
    *,
    fabricante: str | None = None,
    modelo: str | None = None,
    estado: str | None = None,
    tecnologia: str | None = None,
    ubicacion: str | None = None,
) -> list[dict[str, Any]]:
    """Cuenta dispositivos agrupando por fabricante, modelo, estado, tecnologia, ubicacion o firmware."""
    key = _group("group_by", group_by, queries.COUNT_DEVICES_BY)
    params = _device_filters(fabricante, modelo, estado, tecnologia, ubicacion)
    return _run(conn, queries.COUNT_DEVICES_BY[key], params)


def get_device(
    conn: sqlite3.Connection,
    *,
    id_dispositivo: int | None = None,
    numero_serie: str | None = None,
) -> dict[str, Any] | None:
    """Ficha de un dispositivo (por id o número de serie) con su última homologación, último throughput
    e incidentes activos. Devuelve `None` si no existe."""
    params = {"id_dispositivo": _id("id_dispositivo", id_dispositivo), "numero_serie": _text("numero_serie", numero_serie)}
    if params["id_dispositivo"] is None and params["numero_serie"] is None:
        raise QueryError("Indicar id_dispositivo o numero_serie")
    rows = _run(conn, queries.GET_DEVICE, params)
    return rows[0] if rows else None


# --- Firmware -----------------------------------------------------------------------------------------------

def list_firmware_versions(
    conn: sqlite3.Connection,
    *,
    fabricante: str | None = None,
    modelo: str | None = None,
    version: str | None = None,
) -> list[dict[str, Any]]:
    """Versiones de firmware con la cantidad de dispositivos que las tienen instaladas."""
    params = {
        "fabricante": _text("fabricante", fabricante),
        "modelo": _text("modelo", modelo),
        "version": _text("version", version),
    }
    return _run(conn, queries.LIST_FIRMWARE, params)


# --- Pruebas ------------------------------------------------------------------------------------------------

def _test_filters(fabricante, modelo, resultado, id_dispositivo, firmware_version) -> dict[str, Any]:
    return {
        "fabricante": _text("fabricante", fabricante),
        "modelo": _text("modelo", modelo),
        "resultado": _choice("resultado", resultado, TEST_RESULTS),
        "id_dispositivo": _id("id_dispositivo", id_dispositivo),
        "firmware_version": _text("firmware_version", firmware_version),
    }


def list_homologation_results(
    conn: sqlite3.Connection,
    *,
    fabricante: str | None = None,
    modelo: str | None = None,
    resultado: str | None = None,
    id_dispositivo: int | None = None,
    firmware_version: str | None = None,
    limit: int = DEFAULT_LIMIT,
) -> list[dict[str, Any]]:
    """Pruebas de homologación (más recientes primero)."""
    params = _test_filters(fabricante, modelo, resultado, id_dispositivo, firmware_version)
    params["limit"] = _limit(limit)
    return _run(conn, queries.LIST_HOMOLOGATION, params)


def summarize_homologation(
    conn: sqlite3.Connection,
    *,
    fabricante: str | None = None,
    modelo: str | None = None,
    firmware_version: str | None = None,
) -> list[dict[str, Any]]:
    """Cantidad de pruebas de homologación por modelo y resultado."""
    params = _test_filters(fabricante, modelo, None, None, firmware_version)
    return _run(conn, queries.HOMOLOGATION_SUMMARY, params)


def list_throughput_results(
    conn: sqlite3.Connection,
    *,
    fabricante: str | None = None,
    modelo: str | None = None,
    resultado: str | None = None,
    id_dispositivo: int | None = None,
    firmware_version: str | None = None,
    min_kbps: float | None = None,
    max_kbps: float | None = None,
    limit: int = DEFAULT_LIMIT,
) -> list[dict[str, Any]]:
    """Resultados de throughput (kbps), con filtro opcional por rango de rendimiento."""
    params = _test_filters(fabricante, modelo, resultado, id_dispositivo, firmware_version)
    params["min_kbps"] = _number("min_kbps", min_kbps)
    params["max_kbps"] = _number("max_kbps", max_kbps)
    if params["min_kbps"] is not None and params["max_kbps"] is not None and params["min_kbps"] > params["max_kbps"]:
        raise QueryError("min_kbps no puede ser mayor que max_kbps")
    params["limit"] = _limit(limit)
    return _run(conn, queries.LIST_THROUGHPUT, params)


def throughput_stats_by(
    conn: sqlite3.Connection,
    group_by: str,
    *,
    fabricante: str | None = None,
    modelo: str | None = None,
    firmware_version: str | None = None,
) -> list[dict[str, Any]]:
    """Promedio, mínimo y máximo de throughput agrupado por modelo, firmware o dispositivo."""
    key = _group("group_by", group_by, queries.THROUGHPUT_STATS_BY)
    params = _test_filters(fabricante, modelo, None, None, firmware_version)
    return _run(conn, queries.THROUGHPUT_STATS_BY[key], params)


# --- Incidentes ---------------------------------------------------------------------------------------------

def _incident_filters(fabricante, modelo, id_dispositivo, estado, severidad) -> dict[str, Any]:
    return {
        "fabricante": _text("fabricante", fabricante),
        "modelo": _text("modelo", modelo),
        "id_dispositivo": _id("id_dispositivo", id_dispositivo),
        "estado": _choice("estado", estado, INCIDENT_STATES),
        "severidad": _choice("severidad", severidad, SEVERITIES),
    }


def list_incidents(
    conn: sqlite3.Connection,
    *,
    fabricante: str | None = None,
    modelo: str | None = None,
    id_dispositivo: int | None = None,
    estado: str | None = None,
    severidad: str | None = None,
    limit: int = DEFAULT_LIMIT,
) -> list[dict[str, Any]]:
    """Incidentes (más recientes primero)."""
    params = _incident_filters(fabricante, modelo, id_dispositivo, estado, severidad)
    params["limit"] = _limit(limit)
    return _run(conn, queries.LIST_INCIDENTS, params)


def count_incidents_by(
    conn: sqlite3.Connection,
    group_by: str,
    *,
    fabricante: str | None = None,
    modelo: str | None = None,
    id_dispositivo: int | None = None,
    estado: str | None = None,
    severidad: str | None = None,
) -> list[dict[str, Any]]:
    """Cuenta incidentes agrupando por tecnologia, modelo, severidad o estado."""
    key = _group("group_by", group_by, queries.COUNT_INCIDENTS_BY)
    params = _incident_filters(fabricante, modelo, id_dispositivo, estado, severidad)
    return _run(conn, queries.COUNT_INCIDENTS_BY[key], params)

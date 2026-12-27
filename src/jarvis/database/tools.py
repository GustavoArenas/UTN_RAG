"""Herramientas de function calling sobre la base operativa (solo lectura).

Qué ofrece este módulo:
- `get_tool_specs()`: definiciones neutrales (nombre, descripción y JSON Schema de parámetros) derivadas de los
  modelos Pydantic de `schemas.py`. `to_openai_tools`, `to_anthropic_tools` y `to_gemini_declarations` las adaptan
  al formato de cada API (Ollama usa el formato de OpenAI).
- `execute_tool(nombre, argumentos)`: valida la entrada con Pydantic, ejecuta la herramienta con una conexión de
  solo lectura, valida la salida y devuelve siempre un diccionario JSON con un sobre uniforme. Nunca lanza
  excepciones por entradas inválidas del LLM: las informa en `error`.

Sobre correcto:  {"ok": true,  "tool": ..., "filas": n, "datos": ..., "fuente": {...}}
Sobre con error: {"ok": false, "tool": ..., "error": {"tipo": ..., "mensaje": ...}}

Tipos de error: herramienta_desconocida, parametro_invalido, conexion_no_segura, base_no_disponible,
tiempo_agotado, error_base_de_datos, respuesta_invalida.

Las herramientas son del integrante 2; conectarlas al agente (LangGraph) corresponde al integrante 3 en la etapa
final. En la preentrega no se usan (`features.operational_sql: false`). Controles de seguridad: ver `security.py`.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from jarvis.database import inventory_repository as repo
from jarvis.database import schemas
from jarvis.database.connection import DatabaseNotFoundError
from jarvis.database.security import SecurityError, open_agent_connection, require_read_only

MAX_ARGUMENTS_CHARS = 10_000

# Un handler devuelve (filas, modelo de salida con el que se valida cada fila).
Handler = Callable[[sqlite3.Connection, dict[str, Any]], tuple[Any, type[BaseModel]]]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_model: type[BaseModel]
    handler: Handler
    parameters: dict[str, Any] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "parameters", schemas.tool_parameters_schema(self.input_model))


# --- Handlers (reciben los argumentos ya validados, sin los campos None) -----------------------------------

def _h_list_devices(conn: sqlite3.Connection, a: dict[str, Any]):
    return repo.list_devices(conn, **a), schemas.DeviceRow


def _h_count_devices(conn: sqlite3.Connection, a: dict[str, Any]):
    group_by = a.pop("group_by", None)
    if group_by:
        return repo.count_devices_by(conn, group_by, **a), schemas.GroupCountRow
    return [{"cantidad": repo.count_devices(conn, **a)}], schemas.TotalRow


def _h_get_device_status(conn: sqlite3.Connection, a: dict[str, Any]):
    return repo.get_device(conn, **a), schemas.DeviceStatusRow


def _h_list_firmware_versions(conn: sqlite3.Connection, a: dict[str, Any]):
    return repo.list_firmware_versions(conn, **a), schemas.FirmwareRow


def _h_get_homologation_status(conn: sqlite3.Connection, a: dict[str, Any]):
    if a.pop("resumen", False):
        return repo.summarize_homologation(conn, **a), schemas.HomologationSummaryRow
    return repo.list_homologation_results(conn, **a), schemas.HomologationRow


def _h_get_throughput_results(conn: sqlite3.Connection, a: dict[str, Any]):
    group_by = a.pop("group_by", None)
    if group_by:
        return repo.throughput_stats_by(conn, group_by, **a), schemas.ThroughputStatRow
    return repo.list_throughput_results(conn, **a), schemas.ThroughputRow


def _h_get_incidents(conn: sqlite3.Connection, a: dict[str, Any]):
    group_by = a.pop("group_by", None)
    if group_by:
        return repo.count_incidents_by(conn, group_by, **a), schemas.GroupCountRow
    return repo.list_incidents(conn, **a), schemas.IncidentRow


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            "list_devices",
            "Lista dispositivos del inventario (simulado) con fabricante, modelo, tecnología, número de serie, "
            "ubicación, estado y firmware instalado. Todos los filtros son opcionales y se combinan con AND.",
            schemas.ListDevicesInput,
            _h_list_devices,
        ),
        Tool(
            "count_devices",
            "Cuenta dispositivos del inventario. Sin group_by devuelve el total que cumple los filtros; con "
            "group_by devuelve la cantidad por cada grupo (por ejemplo por modelo o por estado).",
            schemas.CountDevicesInput,
            _h_count_devices,
        ),
        Tool(
            "get_device_status",
            "Ficha de un dispositivo: datos, firmware instalado, última prueba de homologación, último throughput "
            "(kbps) e incidentes activos. Requiere id_dispositivo o numero_serie.",
            schemas.GetDeviceStatusInput,
            _h_get_device_status,
        ),
        Tool(
            "list_firmware_versions",
            "Lista versiones de firmware conocidas con la cantidad de dispositivos que las tienen instaladas.",
            schemas.ListFirmwareVersionsInput,
            _h_list_firmware_versions,
        ),
        Tool(
            "get_homologation_status",
            "Resultados de pruebas de homologación (aprobada, reprobada o pendiente), más recientes primero. Con "
            "resumen=true devuelve en cambio la cantidad de pruebas por modelo y resultado.",
            schemas.GetHomologationStatusInput,
            _h_get_homologation_status,
        ),
        Tool(
            "get_throughput_results",
            "Resultados de pruebas de throughput (rendimiento en kbps) con filtros y rango min_kbps/max_kbps. "
            "Con group_by devuelve promedio, mínimo y máximo por modelo, firmware o dispositivo.",
            schemas.GetThroughputResultsInput,
            _h_get_throughput_results,
        ),
        Tool(
            "get_incidents",
            "Incidentes registrados sobre dispositivos, más recientes primero. Con group_by devuelve la cantidad "
            "por tecnología, modelo, severidad o estado (por ejemplo para saber qué tecnología tiene más incidentes).",
            schemas.GetIncidentsInput,
            _h_get_incidents,
        ),
    )
}


# --- Especificaciones para el LLM ---------------------------------------------------------------------------

def get_tool_specs() -> list[dict[str, Any]]:
    """Definiciones neutrales: [{"name", "description", "parameters": <JSON Schema>}]."""
    return [{"name": t.name, "description": t.description, "parameters": t.parameters} for t in TOOLS.values()]


def to_openai_tools() -> list[dict[str, Any]]:
    """Formato de OpenAI y de Ollama (`tools=[{"type": "function", "function": {...}}]`)."""
    return [{"type": "function", "function": spec} for spec in get_tool_specs()]


def to_anthropic_tools() -> list[dict[str, Any]]:
    """Formato de la API de Anthropic (`input_schema`)."""
    return [{"name": s["name"], "description": s["description"], "input_schema": s["parameters"]} for s in get_tool_specs()]


def to_gemini_declarations() -> list[dict[str, Any]]:
    """Formato de Gemini (`function_declarations`); su esquema no admite `additionalProperties`."""
    declarations = []
    for spec in get_tool_specs():
        parameters = {k: v for k, v in spec["parameters"].items() if k != "additionalProperties"}
        if not parameters.get("required"):
            parameters.pop("required", None)
        declarations.append({"name": spec["name"], "description": spec["description"], "parameters": parameters})
    return declarations


# --- Ejecución ----------------------------------------------------------------------------------------------

def _failure(tool: str, tipo: str, mensaje: str) -> dict[str, Any]:
    return schemas.ToolFailure(tool=tool, error=schemas.ToolError(tipo=tipo, mensaje=mensaje)).model_dump(mode="json")


class _InvalidArguments(Exception):
    """Argumentos del LLM que no se pueden interpretar."""


def _parse_arguments(arguments: dict[str, Any] | str | None) -> dict[str, Any]:
    if arguments is None or arguments == "":
        return {}
    if isinstance(arguments, str):
        if len(arguments) > MAX_ARGUMENTS_CHARS:
            raise _InvalidArguments(f"Los argumentos superan {MAX_ARGUMENTS_CHARS} caracteres")
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError as exc:
            raise _InvalidArguments(f"Los argumentos no son JSON válido: {exc.msg}") from exc
    if not isinstance(arguments, dict):
        raise _InvalidArguments("Los argumentos deben ser un objeto JSON")
    return dict(arguments)


def _normalize(tool: Tool, args: dict[str, Any]) -> dict[str, Any]:
    """Un null equivale a "sin filtro"; 5.0 se acepta como 5 para parámetros enteros (algunos LLM lo envían)."""
    properties = tool.parameters["properties"]
    clean: dict[str, Any] = {}
    for key, value in args.items():
        if value is None:
            continue
        if properties.get(key, {}).get("type") == "integer" and isinstance(value, float) and value.is_integer():
            value = int(value)
        clean[key] = value
    return clean


def _validated_rows(data: Any, model: type[BaseModel]) -> Any:
    if data is None:
        return None
    if isinstance(data, list):
        return [model.model_validate(row).model_dump(mode="json") for row in data]
    return model.model_validate(data).model_dump(mode="json")


def execute_tool(
    name: str,
    arguments: dict[str, Any] | str | None = None,
    *,
    conn: sqlite3.Connection | None = None,
    db_path: Path | str | None = None,
) -> dict[str, Any]:
    """Ejecuta una herramienta y devuelve el sobre JSON.

    Sin `conn` abre una conexión de solo lectura propia (con authorizer). Si se pasa `conn` debe ser de solo
    lectura; una conexión con permiso de escritura se rechaza.
    """
    tool = TOOLS.get(name) if isinstance(name, str) else None
    if tool is None:
        return _failure(str(name)[:64], "herramienta_desconocida",
                        f"No existe la herramienta. Disponibles: {', '.join(TOOLS)}")
    try:
        raw = _normalize(tool, _parse_arguments(arguments))
        args = tool.input_model.model_validate(raw).model_dump(exclude_none=True)
    except _InvalidArguments as exc:
        return _failure(name, "parametro_invalido", str(exc))
    except ValidationError as exc:
        return _failure(name, "parametro_invalido", schemas.format_validation_error(exc))

    try:
        if conn is not None:
            require_read_only(conn)
            data, row_model = tool.handler(conn, args)
        else:
            with closing(open_agent_connection(db_path)) as own:
                data, row_model = tool.handler(own, args)
        data = _validated_rows(data, row_model)
    except SecurityError as exc:
        return _failure(name, "conexion_no_segura", str(exc))
    except repo.QueryError as exc:
        return _failure(name, "parametro_invalido", str(exc))
    except DatabaseNotFoundError:
        return _failure(name, "base_no_disponible", "La base de datos operativa no está disponible.")
    except ValidationError:
        # La base devolvió algo que no cumple el contrato; no se entrega al LLM.
        return _failure(name, "respuesta_invalida", "La respuesta de la base de datos no cumple el formato esperado.")
    except sqlite3.OperationalError as exc:
        if "interrupted" in str(exc):
            return _failure(name, "tiempo_agotado", "La consulta superó el tiempo máximo permitido.")
        return _failure(name, "error_base_de_datos", "Falló la consulta a la base de datos operativa.")
    except sqlite3.Error:
        # No se expone el detalle interno de SQLite al LLM.
        return _failure(name, "error_base_de_datos", "Falló la consulta a la base de datos operativa.")

    envelope = schemas.ToolSuccess(
        tool=name,
        filas=0 if data is None else len(data) if isinstance(data, list) else 1,
        datos=data,
        mensaje="No existe un registro con los datos indicados." if data is None else None,
    ).model_dump(mode="json")
    if envelope["mensaje"] is None:
        del envelope["mensaje"]
    return envelope


def execute_tool_json(name: str, arguments: dict[str, Any] | str | None = None, **kwargs: Any) -> str:
    """Igual que `execute_tool` pero devuelve el sobre serializado como texto JSON (para devolver al LLM)."""
    return json.dumps(execute_tool(name, arguments, **kwargs), ensure_ascii=False)

"""Herramientas de function calling (T11) y sus esquemas Pydantic (T12)."""

from __future__ import annotations

import functools
import json
from typing import get_args

import pytest

from jarvis.database import inventory_repository as repo
from jarvis.database import queries, schemas, security, tools

EXPECTED_TOOLS = [
    "list_devices", "count_devices", "get_device_status", "list_firmware_versions",
    "get_homologation_status", "get_throughput_results", "get_incidents",
]


@pytest.fixture
def run(db_path):
    """Ejecuta una herramienta contra la base temporal."""
    return lambda name, args=None, **kw: tools.execute_tool(name, args, db_path=db_path, **kw)


# --- Especificaciones ---------------------------------------------------------------------------------------

def test_tool_catalog():
    assert list(tools.TOOLS) == EXPECTED_TOOLS
    assert [s["name"] for s in tools.get_tool_specs()] == EXPECTED_TOOLS


def test_specs_are_valid_json_schema():
    jsonschema = pytest.importorskip("jsonschema")
    for spec in tools.get_tool_specs():
        jsonschema.Draft202012Validator.check_schema(spec["parameters"])
        assert spec["description"]
        assert spec["parameters"]["additionalProperties"] is False


def test_specs_expose_enums_and_limits():
    props = {s["name"]: s["parameters"]["properties"] for s in tools.get_tool_specs()}
    assert props["list_devices"]["estado"]["enum"] == list(get_args(schemas.DeviceState))
    assert props["list_devices"]["limit"]["maximum"] == repo.MAX_LIMIT
    assert props["count_devices"]["group_by"]["enum"] == list(get_args(schemas.DeviceGroup))
    assert all("anyOf" not in p and "default" not in p for ps in props.values() for p in ps.values())


def test_get_device_status_has_no_required_fields_in_schema_but_needs_one_at_runtime(run):
    assert tools.TOOLS["get_device_status"].parameters["required"] == []
    assert run("get_device_status", {})["error"]["tipo"] == "parametro_invalido"


def test_provider_formats():
    specs = tools.get_tool_specs()
    openai = tools.to_openai_tools()
    assert openai[0] == {"type": "function", "function": specs[0]}
    anthropic = tools.to_anthropic_tools()
    assert anthropic[0]["input_schema"] == specs[0]["parameters"] and "parameters" not in anthropic[0]
    gemini = tools.to_gemini_declarations()
    assert all("additionalProperties" not in g["parameters"] for g in gemini)
    for fmt in (openai, anthropic, gemini):
        json.dumps(fmt)


def test_literals_match_queries_and_repository():
    """Evita que los valores de los esquemas se desalineen de las plantillas y de las restricciones CHECK."""
    assert set(get_args(schemas.DeviceGroup)) == set(queries.COUNT_DEVICES_BY)
    assert set(get_args(schemas.ThroughputGroup)) == set(queries.THROUGHPUT_STATS_BY)
    assert set(get_args(schemas.IncidentGroup)) == set(queries.COUNT_INCIDENTS_BY)
    assert repo.DEVICE_STATES == set(get_args(schemas.DeviceState))
    assert repo.TEST_RESULTS == set(get_args(schemas.TestResult))


def test_literals_match_the_database_check_constraints(mem_db):
    ddl = " ".join(r[0] for r in mem_db.execute("SELECT sql FROM sqlite_master WHERE type='table'"))
    for literal in (schemas.DeviceState, schemas.TestResult, schemas.Severity, schemas.IncidentState):
        for value in get_args(literal):
            assert f"'{value}'" in ddl


# --- Ejecución correcta -------------------------------------------------------------------------------------

def test_success_envelope(run):
    result = run("count_devices")
    assert result["ok"] is True and result["tool"] == "count_devices"
    assert result["datos"] == [{"cantidad": 20}] and result["filas"] == 1
    assert result["fuente"]["sintetico"] is True and "mensaje" not in result


@pytest.mark.parametrize(
    "name, args, rows",
    [
        ("list_devices", {"modelo": "BC950K-GL"}, 6),
        ("count_devices", {"group_by": "modelo"}, 3),
        ("list_firmware_versions", {}, 2),
        ("get_homologation_status", {}, 20),
        ("get_homologation_status", {"resumen": True}, 5),
        ("get_throughput_results", {}, 19),
        ("get_throughput_results", {"group_by": "firmware"}, 3),
        ("get_incidents", {}, 12),
        ("get_incidents", {"group_by": "severidad"}, 4),
        ("get_device_status", {"id_dispositivo": 12}, 1),
    ],
)
def test_each_tool_returns_rows(run, name, args, rows):
    result = run(name, args)
    assert result["ok"] is True, result
    assert result["filas"] == rows


def test_device_status_card(run):
    card = run("get_device_status", {"numero_serie": "SIM-BC660KTEB-0002"})["datos"]
    assert card["modelo"] == "BC660K-GL-TE-B" and card["ultimo_rendimiento_kbps"] == 38.0


def test_arguments_as_json_text_null_and_integral_float(run):
    assert run("count_devices", '{"modelo": "BC660K-GL", "estado": "activo"}')["datos"] == [{"cantidad": 6}]
    assert run("list_devices", {"limit": 2.0, "estado": None})["filas"] == 2
    assert run("count_devices", "")["ok"] is True
    assert run("count_devices", None)["ok"] is True


def test_nonexistent_record_is_ok_with_null_data(run):
    result = run("get_device_status", {"id_dispositivo": 9999})
    assert result["ok"] is True and result["datos"] is None and result["filas"] == 0
    assert "No existe" in result["mensaje"]


def test_empty_result_list(run):
    result = run("list_devices", {"modelo": "MODELO-INEXISTENTE"})
    assert result["ok"] is True and result["datos"] == [] and result["filas"] == 0


def test_json_text_output(db_path):
    text = tools.execute_tool_json("count_devices", None, db_path=db_path)
    assert json.loads(text)["datos"] == [{"cantidad": 20}]


# --- Parámetros inválidos -----------------------------------------------------------------------------------

BAD_CALLS = {
    "texto con NUL": ("list_devices", {"fabricante": "Quectel\x00'; DROP TABLE pruebas;--"}),
    "texto con salto de línea": ("list_devices", {"modelo": "BC660K\nDROP"}),
    "texto de 101 caracteres": ("list_devices", {"modelo": "a" * 101}),
    "texto vacío": ("list_devices", {"modelo": "   "}),
    "limit como texto": ("list_devices", {"limit": "5"}),
    "limit booleano": ("list_devices", {"limit": True}),
    "limit decimal": ("list_devices", {"limit": 2.5}),
    "limit cero": ("list_devices", {"limit": 0}),
    "limit excesivo": ("list_devices", {"limit": 201}),
    "id enorme": ("get_device_status", {"id_dispositivo": 2**40}),
    "id como texto": ("get_device_status", {"id_dispositivo": "1 OR 1=1"}),
    "sin id ni serie": ("get_device_status", {}),
    "kbps NaN": ("get_throughput_results", '{"min_kbps": NaN}'),
    "kbps infinito": ("get_throughput_results", {"max_kbps": float("inf")}),
    "kbps negativo": ("get_throughput_results", {"min_kbps": -3}),
    "min mayor que max": ("get_throughput_results", {"min_kbps": 50, "max_kbps": 10}),
    "objeto anidado": ("list_devices", {"modelo": {"$ne": None}}),
    "lista": ("list_devices", {"modelo": ["a", "b"]}),
    "parámetro desconocido": ("list_devices", {"sql": "SELECT * FROM pruebas"}),
    "estado inválido": ("list_devices", {"estado": "roto"}),
    "group_by inválido": ("count_devices", {"group_by": "modelo; DROP TABLE x"}),
    "resumen con resultado y limit": ("get_homologation_status", {"resumen": True, "resultado": "aprobada", "limit": 5}),
    "group_by con limit": ("get_incidents", {"group_by": "estado", "limit": 5}),
    "group_by con min_kbps": ("get_throughput_results", {"group_by": "modelo", "min_kbps": 1}),
    "resumen no booleano": ("get_homologation_status", {"resumen": "si"}),
    "JSON roto": ("list_devices", '{"modelo": '),
    "argumentos que no son objeto": ("list_devices", "[1]"),
    "argumentos gigantes": ("list_devices", '{"modelo": "' + "a" * 20_000 + '"}'),
}


@pytest.mark.parametrize("name, args", BAD_CALLS.values(), ids=BAD_CALLS.keys())
def test_invalid_input_is_reported_not_raised(run, name, args):
    result = run(name, args)
    assert result["ok"] is False
    assert result["error"]["tipo"] == "parametro_invalido"
    assert result["error"]["mensaje"]


def test_error_messages_do_not_echo_hostile_input(run):
    hostile = "Quectel\x00'; DROP TABLE pruebas;--"
    message = run("list_devices", {"fabricante": hostile})["error"]["mensaje"]
    assert "DROP" not in message and "Quectel" not in message
    message = run("list_devices", {"modelo": "x" * 101})["error"]["mensaje"]
    assert "xxx" not in message


def test_error_messages_are_in_spanish_and_name_the_field(run):
    message = run("list_devices", {"estado": "roto"})["error"]["mensaje"]
    assert message.startswith("estado:") and "admitidos" in message and " o " in message
    assert "se admiten" in run("get_homologation_status", {"resumen": True, "resultado": "aprobada", "limit": 1})["error"]["mensaje"]


@pytest.mark.parametrize("name", ["exec_sql", "drop_table", "list_devices'; DROP", "", None, 5])
def test_unknown_tool(run, name):
    result = run(name, {})
    assert result["ok"] is False and result["error"]["tipo"] == "herramienta_desconocida"


def test_injection_in_a_valid_text_field_returns_no_rows(run):
    assert run("list_devices", {"fabricante": "Quectel' OR 1=1 --"})["datos"] == []


# --- Errores de infraestructura -----------------------------------------------------------------------------

def test_missing_database(tmp_path):
    result = tools.execute_tool("list_devices", {}, db_path=tmp_path / "no_existe.sqlite")
    assert result["error"]["tipo"] == "base_no_disponible"


def test_writable_connection_is_rejected(db_path):
    from jarvis.database.connection import connect

    writable = connect(db_path)
    try:
        result = tools.execute_tool("list_devices", {}, conn=writable)
    finally:
        writable.close()
    assert result["error"]["tipo"] == "conexion_no_segura"


def test_read_only_connection_provided_by_the_caller_is_accepted(ro_conn):
    assert tools.execute_tool("count_devices", {}, conn=ro_conn)["ok"] is True


def test_agent_connection_provided_by_the_caller_is_accepted(conn):
    """Regresión: la conexión del agente (con authorizer) también debe poder pasarse a execute_tool."""
    assert tools.execute_tool("count_devices", {}, conn=conn)["ok"] is True


def test_sqlite_errors_are_generic(run, monkeypatch):
    monkeypatch.setattr(queries, "LIST_DEVICES", "SELECT columna_que_no_existe FROM dispositivos WHERE :fabricante IS NULL OR :modelo IS NULL OR :estado IS NULL OR :tecnologia IS NULL OR :ubicacion IS NULL OR :limit IS NULL")
    result = run("list_devices", {})
    assert result["error"]["tipo"] == "error_base_de_datos"
    assert "columna_que_no_existe" not in result["error"]["mensaje"]


def test_query_timeout_is_reported(run, monkeypatch):
    monkeypatch.setattr(queries, "LIST_DEVICES", "WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r) SELECT COUNT(*) AS cantidad FROM r WHERE :fabricante IS NULL OR :modelo IS NULL OR :estado IS NULL OR :tecnologia IS NULL OR :ubicacion IS NULL OR :limit IS NULL")
    monkeypatch.setattr(repo, "query_timeout", functools.partial(security.query_timeout, seconds=0.3))
    assert run("list_devices", {})["error"]["tipo"] == "tiempo_agotado"


def test_invalid_database_output_is_not_delivered(run, monkeypatch):
    monkeypatch.setattr(repo, "list_devices", lambda conn, **kw: [{"id_dispositivo": 1, "columna_inesperada": "x"}])
    assert run("list_devices", {})["error"]["tipo"] == "respuesta_invalida"


def test_out_of_domain_database_value_is_not_delivered(run, monkeypatch):
    original = repo.list_devices
    monkeypatch.setattr(repo, "list_devices", lambda conn, **kw: [{**original(conn, limit=1)[0], "estado": "valor-no-valido"}])
    assert run("list_devices", {})["error"]["tipo"] == "respuesta_invalida"

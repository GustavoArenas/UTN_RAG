"""Consultas parametrizadas del repositorio (T10): casos correctos, registros inexistentes y parámetros inválidos."""

from __future__ import annotations

import pytest

from jarvis.database import inventory_repository as repo
from jarvis.database import queries

INJECTIONS = [
    "Quectel' OR '1'='1",
    "x'; DROP TABLE dispositivos;--",
    "' UNION SELECT numero_serie FROM dispositivos --",
    "%",
    "BC660K-GL%",
    "\\",
]


# --- Dispositivos -------------------------------------------------------------------------------------------

def test_count_devices_total_and_by_model(conn):
    assert repo.count_devices(conn) == 20
    assert repo.count_devices(conn, modelo="BC660K-GL") == 10      # coincidencia exacta: no incluye la placa TE-B
    assert repo.count_devices(conn, modelo="BC660K-GL-TE-B") == 4
    assert repo.count_devices(conn, modelo="BC950K-GL") == 6


def test_text_filters_ignore_case(conn):
    assert repo.count_devices(conn, modelo="bc660k-gl") == repo.count_devices(conn, modelo="BC660K-GL")
    assert repo.count_devices(conn, fabricante="QUECTEL") == 20


def test_filters_combine_with_and(conn):
    assert repo.count_devices(conn, fabricante="Quectel", modelo="BC660K-GL", estado="activo") == 6
    assert repo.count_devices(conn, estado="baja") == 1


def test_depot_location(conn):
    rows = repo.list_devices(conn, ubicacion="depósito")
    assert {r["numero_serie"] for r in rows} == {"SIM-BC660K-0004", "SIM-BC660K-0009", "SIM-BC950K-0004"}


def test_list_devices_columns_and_order(conn):
    rows = repo.list_devices(conn, modelo="BC660K-GL-TE-B")
    assert [r["id_dispositivo"] for r in rows] == [11, 12, 13, 14]
    assert set(rows[0]) == {"id_dispositivo", "fabricante", "modelo", "tecnologia", "numero_serie",
                            "ubicacion", "estado", "fecha_alta", "firmware_version"}
    assert rows[2]["firmware_version"] == "BC660KGLAAR01A01"


def test_list_devices_limit(conn):
    assert len(repo.list_devices(conn, limit=3)) == 3
    assert len(repo.list_devices(conn)) == 20


@pytest.mark.parametrize("group_by", sorted(queries.COUNT_DEVICES_BY))
def test_count_devices_by_always_sums_to_the_total(conn, group_by):
    groups = repo.count_devices_by(conn, group_by)
    assert sum(g["cantidad"] for g in groups) == 20


def test_count_devices_by_values(conn):
    assert {g["grupo"]: g["cantidad"] for g in repo.count_devices_by(conn, "modelo")} == {
        "BC660K-GL": 10, "BC950K-GL": 6, "BC660K-GL-TE-B": 4}
    assert {g["grupo"]: g["cantidad"] for g in repo.count_devices_by(conn, "firmware")} == {
        "BC660KGLAAR01A03": 9, "BC660KGLAAR01A01": 5, "(sin dato)": 6}
    assert {g["grupo"]: g["cantidad"] for g in repo.count_devices_by(conn, "estado", modelo="BC950K-GL")} == {
        "activo": 3, "en_laboratorio": 2, "inactivo": 1}


def test_get_device_card(conn):
    card = repo.get_device(conn, id_dispositivo=5)
    assert card["numero_serie"] == "SIM-BC660K-0005"
    assert card["firmware_version"] == "BC660KGLAAR01A03"
    assert card["homologacion_resultado"] == "aprobada"
    assert card["ultimo_rendimiento_kbps"] == 25.1          # la repetición posterior a la actualización de firmware
    assert card["ultimo_rendimiento_fecha"] == "2025-08-20"
    assert card["incidentes_activos"] == 0


def test_get_device_by_serial_ignores_case_and_counts_active_incidents(conn):
    card = repo.get_device(conn, numero_serie="sim-bc950k-0006")
    assert card["id_dispositivo"] == 20
    assert card["incidentes_activos"] == 1


@pytest.mark.parametrize("kwargs", [{"id_dispositivo": 9999}, {"numero_serie": "NO-EXISTE"}])
def test_get_device_nonexistent_returns_none(conn, kwargs):
    assert repo.get_device(conn, **kwargs) is None


@pytest.mark.parametrize(
    "call",
    [
        lambda c: repo.list_devices(c, modelo="MODELO-INEXISTENTE"),
        lambda c: repo.list_devices(c, fabricante="Huawei"),
        lambda c: repo.list_firmware_versions(c, version="NO-EXISTE"),
        lambda c: repo.list_homologation_results(c, modelo="MODELO-INEXISTENTE"),
        lambda c: repo.list_throughput_results(c, min_kbps=1000),
        lambda c: repo.list_incidents(c, id_dispositivo=9999),
        lambda c: repo.count_devices_by(c, "modelo", fabricante="Huawei"),
    ],
)
def test_nonexistent_records_return_empty_lists(conn, call):
    assert call(conn) == []


def test_count_of_nonexistent_is_zero(conn):
    assert repo.count_devices(conn, modelo="MODELO-INEXISTENTE") == 0


# --- Firmware -----------------------------------------------------------------------------------------------

def test_firmware_versions_with_installed_counts(conn):
    rows = repo.list_firmware_versions(conn)
    assert [(r["version"], r["dispositivos_instalados"]) for r in rows] == [
        ("BC660KGLAAR01A01", 5), ("BC660KGLAAR01A03", 9)]
    assert all(r["fecha_lanzamiento"] is None for r in rows)      # no figura en los manuales


def test_firmware_filters(conn):
    assert len(repo.list_firmware_versions(conn, version="bc660kglaar01a03")) == 1
    assert len(repo.list_firmware_versions(conn, modelo="BC660K-GL")) == 2
    assert repo.list_firmware_versions(conn, modelo="BC950K-GL") == []


# --- Homologación -------------------------------------------------------------------------------------------

def test_homologation_summary(conn):
    summary = {(r["modelo"], r["resultado"]): r["cantidad"] for r in repo.summarize_homologation(conn)}
    assert summary == {
        ("BC660K-GL", "aprobada"): 8, ("BC660K-GL", "reprobada"): 2,
        ("BC660K-GL-TE-B", "aprobada"): 4,
        ("BC950K-GL", "aprobada"): 5, ("BC950K-GL", "pendiente"): 1,
    }


def test_homologation_filters(conn):
    failed = repo.list_homologation_results(conn, resultado="reprobada")
    assert [r["id_dispositivo"] for r in failed] == [9, 4]        # más recientes primero
    assert len(repo.list_homologation_results(conn, id_dispositivo=5)) == 1
    assert len(repo.list_homologation_results(conn)) == 20


# --- Throughput ---------------------------------------------------------------------------------------------

def test_throughput_range_filter(conn):
    rows = repo.list_throughput_results(conn, min_kbps=30, max_kbps=45)
    assert {r["id_dispositivo"] for r in rows} == {7, 10, 11, 12, 14}
    assert all(30 <= r["rendimiento_kbps"] <= 45 for r in rows)


def test_throughput_by_firmware_and_result(conn):
    rows = repo.list_throughput_results(conn, modelo="BC660K-GL", firmware_version="BC660KGLAAR01A03")
    assert sorted(r["rendimiento_kbps"] for r in rows) == [6.2, 20.5, 25.1, 31.7, 35.2]
    assert [r["id_dispositivo"] for r in repo.list_throughput_results(conn, resultado="reprobada")] == [16, 8]


def test_throughput_stats(conn):
    stats = {s["grupo"]: s for s in repo.throughput_stats_by(conn, "modelo")}
    assert stats["BC660K-GL"]["pruebas"] == 10
    assert stats["BC660K-GL"]["promedio_kbps"] == 23.11
    assert stats["BC660K-GL"]["minimo_kbps"] == 6.2
    assert stats["BC660K-GL-TE-B"]["maximo_kbps"] == 41.6
    assert sum(s["pruebas"] for s in repo.throughput_stats_by(conn, "firmware")) == 19


# --- Incidentes ---------------------------------------------------------------------------------------------

def test_incidents(conn):
    assert {r["id_incidente"] for r in repo.list_incidents(conn, estado="abierto")} == {6, 11}
    assert len(repo.list_incidents(conn)) == 12
    assert [r["grupo"] for r in repo.count_incidents_by(conn, "tecnologia")] == ["NB-IoT"]
    assert sum(r["cantidad"] for r in repo.count_incidents_by(conn, "severidad")) == 12


# --- Parámetros inválidos -----------------------------------------------------------------------------------

@pytest.mark.parametrize(
    "call",
    [
        lambda c: repo.list_devices(c, estado="roto"),
        lambda c: repo.list_devices(c, limit=0),
        lambda c: repo.list_devices(c, limit=201),              # valor literal: no depende de la constante
        lambda c: repo.list_devices(c, limit=repo.MAX_LIMIT + 1),
        lambda c: repo.list_devices(c, limit=True),
        lambda c: repo.list_devices(c, limit="5"),
        lambda c: repo.list_devices(c, modelo="   "),
        lambda c: repo.list_devices(c, modelo="a" * (repo.MAX_TEXT_LENGTH + 1)),
        lambda c: repo.list_devices(c, modelo=123),
        lambda c: repo.get_device(c),
        lambda c: repo.get_device(c, id_dispositivo=-1),
        lambda c: repo.get_device(c, id_dispositivo=0),
        lambda c: repo.get_device(c, id_dispositivo="1"),
        lambda c: repo.count_devices_by(c, "modelo; DROP TABLE pruebas"),
        lambda c: repo.count_devices_by(c, "columna_inexistente"),
        lambda c: repo.list_homologation_results(c, resultado="quizas"),
        lambda c: repo.list_throughput_results(c, min_kbps=50, max_kbps=10),
        lambda c: repo.list_throughput_results(c, min_kbps=-1),
        lambda c: repo.list_throughput_results(c, min_kbps=float("nan")),
        lambda c: repo.throughput_stats_by(c, "severidad"),
        lambda c: repo.list_incidents(c, severidad="enorme"),
        lambda c: repo.count_incidents_by(c, "fabricante"),
    ],
)
def test_invalid_parameters_raise_query_error(conn, call):
    with pytest.raises(repo.QueryError):
        call(conn)


@pytest.mark.parametrize("payload", INJECTIONS)
@pytest.mark.parametrize("field", ["fabricante", "modelo", "tecnologia", "ubicacion"])
def test_injection_strings_are_treated_as_plain_values(conn, field, payload):
    assert repo.list_devices(conn, **{field: payload}) == []
    assert repo.count_devices(conn, **{field: payload}) == 0
    assert repo.count_devices(conn) == 20          # las tablas siguen intactas


def test_queries_never_embed_user_values():
    """Las plantillas solo usan parámetros nombrados: ninguna contiene literales de filtro ni formato de texto."""
    templates = [v for n, v in vars(queries).items() if isinstance(v, str) and n.isupper() and not n.startswith("_")]
    templates += [*queries.COUNT_DEVICES_BY.values(), *queries.THROUGHPUT_STATS_BY.values(), *queries.COUNT_INCIDENTS_BY.values()]
    for sql in templates:
        assert "{" not in sql and "%s" not in sql and "?" not in sql

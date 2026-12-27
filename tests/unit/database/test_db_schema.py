"""Esquema, migraciones, seed y construcción de la base (T08/T09)."""

from __future__ import annotations

import sqlite3

import pytest

from jarvis.database import connect
from jarvis.database.build import BuildError, build_database
from jarvis.database.migrate import MigrationError, apply_migrations, current_version, list_migrations
from jarvis.database.seed import MAX_UL_KBPS, SeedError, load_seed, seed_database, validate_seed

TABLES = {"fabricantes", "firmware", "dispositivos", "pruebas", "incidentes"}


# --- Esquema ------------------------------------------------------------------------------------------------

def test_only_the_five_agreed_tables_exist(ro_conn):
    names = {r[0] for r in ro_conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert names == TABLES


def test_schema_version_and_integrity(ro_conn):
    assert current_version(ro_conn) == 1
    assert ro_conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert ro_conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert ro_conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_row_counts_match_the_seed(ro_conn, seed):
    for table in TABLES:
        assert ro_conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == len(seed[table])
    assert len(seed["dispositivos"]) == 20


def test_apply_migrations_is_idempotent(mem_db):
    assert current_version(mem_db) == 1
    assert apply_migrations(mem_db) == []


def test_migration_names_are_validated(tmp_path):
    (tmp_path / "mala.sql").write_text("SELECT 1;")
    with pytest.raises(MigrationError):
        list_migrations(tmp_path)


def test_failed_migration_rolls_back(tmp_path):
    (tmp_path / "0001_rota.sql").write_text("CREATE TABLE a (x INTEGER); INSERT INTO no_existe VALUES (1);")
    conn = sqlite3.connect(":memory:")
    with pytest.raises(MigrationError):
        apply_migrations(conn, tmp_path)
    assert current_version(conn) == 0
    assert conn.execute("SELECT name FROM sqlite_master WHERE name='a'").fetchall() == []


# --- Restricciones de la base -------------------------------------------------------------------------------

DEVICE = "INSERT INTO dispositivos(id_fabricante, modelo, tecnologia, numero_serie, estado, fecha_alta) VALUES (1,'M','NB-IoT',{serie},{estado},'2025-01-01')"

INVALID_WRITES = {
    "estado de dispositivo inválido": DEVICE.format(serie="'S2'", estado="'roto'"),
    "número de serie duplicado": DEVICE.format(serie="'S1'", estado="'activo'"),
    "fabricante inexistente": "INSERT INTO dispositivos(id_fabricante, modelo, tecnologia, numero_serie, estado, fecha_alta) VALUES (99,'M','NB-IoT','S3','activo','2025-01-01')",
    "incidente de un dispositivo inexistente": "INSERT INTO incidentes(id_dispositivo, severidad, descripcion, estado, fecha_apertura) VALUES (99,'baja','x','abierto','2025-01-01T00:00:00Z')",
    "severidad inválida": "INSERT INTO incidentes(id_dispositivo, severidad, descripcion, estado, fecha_apertura) VALUES (1,'enorme','x','abierto','2025-01-01T00:00:00Z')",
    "cierre anterior a la apertura": "INSERT INTO incidentes(id_dispositivo, severidad, descripcion, estado, fecha_apertura, fecha_cierre) VALUES (1,'baja','x','cerrado','2025-02-01T00:00:00Z','2025-01-01T00:00:00Z')",
    "throughput sin rendimiento": "INSERT INTO pruebas(id_dispositivo, tipo_prueba, resultado, fecha_prueba) VALUES (1,'throughput','aprobada','2025-01-02')",
    "homologación con rendimiento": "INSERT INTO pruebas(id_dispositivo, tipo_prueba, resultado, rendimiento_kbps, fecha_prueba) VALUES (1,'homologacion','aprobada',5,'2025-01-02')",
    "rendimiento negativo": "INSERT INTO pruebas(id_dispositivo, tipo_prueba, resultado, rendimiento_kbps, fecha_prueba) VALUES (1,'throughput','aprobada',-1,'2025-01-02')",
    "tipo de prueba inválido": "INSERT INTO pruebas(id_dispositivo, tipo_prueba, resultado, fecha_prueba) VALUES (1,'otra','aprobada','2025-01-02')",
    "resultado de prueba inválido": "INSERT INTO pruebas(id_dispositivo, tipo_prueba, resultado, fecha_prueba) VALUES (1,'homologacion','quizas','2025-01-02')",
    "firmware duplicado": "INSERT INTO firmware(id_fabricante, modelo_compatible, version) VALUES (1,'M','V1')",
    "fabricante duplicado": "INSERT INTO fabricantes(nombre) VALUES ('Q')",
}


@pytest.fixture
def populated(mem_db):
    mem_db.execute("INSERT INTO fabricantes(id_fabricante, nombre) VALUES (1,'Q')")
    mem_db.execute("INSERT INTO firmware(id_fabricante, modelo_compatible, version) VALUES (1,'M','V1')")
    mem_db.execute(DEVICE.format(serie="'S1'", estado="'activo'"))
    return mem_db


@pytest.mark.parametrize("sql", INVALID_WRITES.values(), ids=INVALID_WRITES.keys())
def test_database_rejects_invalid_rows(populated, sql):
    with pytest.raises(sqlite3.IntegrityError):
        populated.execute(sql)


@pytest.mark.parametrize("table, child", [("fabricantes", "dispositivos"), ("dispositivos", "incidentes"), ("firmware", "dispositivos")])
def test_parents_with_children_cannot_be_deleted(populated, table, child):
    populated.execute("INSERT INTO incidentes(id_dispositivo, severidad, descripcion, estado, fecha_apertura) VALUES (1,'baja','x','abierto','2025-01-01T00:00:00Z')")
    populated.execute("UPDATE dispositivos SET id_firmware = 1")
    with pytest.raises(sqlite3.IntegrityError):
        populated.execute(f"DELETE FROM {table}")


# --- Seed sintético coherente con los manuales -------------------------------------------------------------

def test_seed_is_valid_and_marked_synthetic(seed):
    validate_seed(seed)
    assert seed["_meta"]["sintetico"] is True
    assert all(d["numero_serie"].startswith("SIM-") for d in seed["dispositivos"])
    assert all(p["observaciones"].startswith("[SINTÉTICO]") for p in seed["pruebas"])
    assert all(i["descripcion"].startswith("[SINTÉTICO]") for i in seed["incidentes"])


def test_seed_matches_the_manuals(seed):
    """Datos verificados en data/manuals/: fabricante, modelos y las dos únicas versiones de firmware halladas."""
    assert [f["nombre"] for f in seed["fabricantes"]] == ["Quectel"]
    assert {f["version"] for f in seed["firmware"]} == {"BC660KGLAAR01A01", "BC660KGLAAR01A03"}
    assert {d["modelo"] for d in seed["dispositivos"]} == {"BC660K-GL", "BC950K-GL", "BC660K-GL-TE-B"}
    assert {d["tecnologia"] for d in seed["dispositivos"]} == {"NB-IoT"}


def test_bc950k_has_no_undocumented_firmware(seed):
    """Los manuales no documentan una cadena de firmware para BC950K-GL: no se inventa."""
    assert all(d["id_firmware"] is None for d in seed["dispositivos"] if d["modelo"] == "BC950K-GL")


def test_throughput_values_respect_the_module_limit(seed):
    rates = [p["rendimiento_kbps"] for p in seed["pruebas"] if p["tipo_prueba"] == "throughput"]
    assert rates and all(0 <= r <= MAX_UL_KBPS for r in rates)


def test_every_test_firmware_applies_to_the_device(seed):
    """El firmware instalado y el usado en cada prueba debe ser del mismo fabricante y modelo que el dispositivo
    (la placa BC660K-GL-TE-B lleva un módulo BC660K-GL)."""
    firmware = {f["id_firmware"]: f for f in seed["firmware"]}
    devices = {d["id_dispositivo"]: d for d in seed["dispositivos"]}
    pairs = [(d, d["id_firmware"]) for d in seed["dispositivos"]]
    pairs += [(devices[p["id_dispositivo"]], p["id_firmware"]) for p in seed["pruebas"]]
    for device, fw_id in pairs:
        if fw_id is not None:
            assert device["id_fabricante"] == firmware[fw_id]["id_fabricante"]
            assert device["modelo"].startswith(firmware[fw_id]["modelo_compatible"])


def _mutate(seed, table, index, **changes):
    seed[table][index].update(changes)


@pytest.mark.parametrize(
    "table, index, changes",
    [
        ("dispositivos", 0, {"numero_serie": "REAL-0001"}),
        ("dispositivos", 14, {"id_firmware": 1}),                        # BC950K-GL con firmware de BC660K-GL
        ("firmware", 0, {"id_fabricante": 2}),                           # fabricante inexistente en el seed
        ("pruebas", 20, {"rendimiento_kbps": 500.0}),                    # supera el máximo del módulo
        ("pruebas", 0, {"fecha_prueba": "2000-01-01"}),                  # anterior al alta del dispositivo
        ("pruebas", 0, {"observaciones": "sin marca"}),
        ("pruebas", 0, {"id_dispositivo": 999}),
        ("incidentes", 1, {"fecha_cierre": None}),                       # cerrado sin fecha de cierre
        ("incidentes", 0, {"fecha_cierre": "2030-01-01T00:00:00Z"}),     # en análisis con fecha de cierre
        ("incidentes", 0, {"fecha_apertura": "2000-01-01T00:00:00Z"}),   # anterior al alta
    ],
)
def test_validate_seed_rejects_incoherent_data(seed, table, index, changes):
    _mutate(seed, table, index, **changes)
    with pytest.raises(SeedError):
        validate_seed(seed)


def test_load_seed_errors(tmp_path):
    with pytest.raises(SeedError):
        load_seed(tmp_path / "no_existe.json")
    incomplete = tmp_path / "incompleto.json"
    incomplete.write_text('{"fabricantes": []}', encoding="utf-8")
    with pytest.raises(SeedError):
        load_seed(incomplete)


def test_seed_database_is_atomic(mem_db, seed):
    """Si una fila falla, no queda ninguna fila a medio cargar."""
    seed["incidentes"][0]["severidad"] = "enorme"          # pasa validate_seed pero la base la rechaza
    with pytest.raises(sqlite3.IntegrityError):
        seed_database(mem_db, seed)
    assert all(mem_db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == 0 for t in TABLES)


# --- Construcción -------------------------------------------------------------------------------------------

def test_build_requires_force_to_overwrite(tmp_path):
    target = tmp_path / "base.sqlite"
    counts = build_database(target)
    assert counts["dispositivos"] == 20
    with pytest.raises(BuildError):
        build_database(target)
    assert build_database(target, overwrite=True) == counts


def test_failed_build_keeps_the_previous_database(tmp_path, seed):
    import json

    target = tmp_path / "base.sqlite"
    build_database(target)
    original = target.read_bytes()
    seed["dispositivos"][0]["numero_serie"] = "REAL-0001"
    bad_seed = tmp_path / "malo.json"
    bad_seed.write_text(json.dumps(seed), encoding="utf-8")
    with pytest.raises(SeedError):
        build_database(target, bad_seed, overwrite=True)
    assert target.read_bytes() == original
    assert not (tmp_path / "base.sqlite.tmp").exists()


def test_build_is_deterministic(tmp_path):
    def dump(path):
        c = connect(path, read_only=True)
        try:
            return list(c.iterdump())
        finally:
            c.close()

    build_database(tmp_path / "a.sqlite")
    build_database(tmp_path / "b.sqlite")
    assert dump(tmp_path / "a.sqlite") == dump(tmp_path / "b.sqlite")

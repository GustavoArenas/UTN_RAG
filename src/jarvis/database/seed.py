"""Carga determinista de los datos operativos SIMULADOS (`data/fixtures/operational_seed.json`).

Los datos son sintéticos y coherentes con `data/manuals/` (ver `_meta` del JSON). Antes de insertar se
validan reglas entre filas que SQLite no puede expresar con restricciones simples.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from jarvis.settings import REPO_ROOT

DEFAULT_SEED_PATH = REPO_ROOT / "data" / "fixtures" / "operational_seed.json"

# Orden de inserción: respeta las claves foráneas.
TABLE_ORDER = ("fabricantes", "firmware", "dispositivos", "pruebas", "incidentes")

# Máximo de subida (UL) del módulo según Hardware Design V1.5 (multi-tone). Ningún valor simulado lo supera.
MAX_UL_KBPS = 158.5


class SeedError(Exception):
    """Los datos de seed son inválidos o incoherentes."""


def load_seed(path: Path | str | None = None) -> dict[str, Any]:
    seed_path = Path(path) if path else DEFAULT_SEED_PATH
    if not seed_path.is_file():
        raise SeedError(f"No existe el archivo de datos: {seed_path}")
    with seed_path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    missing = [t for t in TABLE_ORDER if t not in data]
    if missing:
        raise SeedError(f"Faltan tablas en el seed: {', '.join(missing)}")
    return data


def validate_seed(data: dict[str, Any]) -> None:
    """Comprueba la coherencia entre filas. Lanza `SeedError` ante la primera incoherencia."""
    firmware = {f["id_firmware"]: f for f in data["firmware"]}
    devices = {d["id_dispositivo"]: d for d in data["dispositivos"]}

    def check_firmware(fw_id: int | None, device: dict[str, Any], contexto: str) -> None:
        if fw_id is None:
            return
        fw = firmware.get(fw_id)
        if fw is None:
            raise SeedError(f"{contexto}: firmware inexistente ({fw_id})")
        if fw["id_fabricante"] != device["id_fabricante"]:
            raise SeedError(f"{contexto}: el firmware {fw_id} es de otro fabricante")
        # La placa BC660K-GL-TE-B lleva un módulo BC660K-GL: el modelo debe empezar con el compatible.
        if not device["modelo"].startswith(fw["modelo_compatible"]):
            raise SeedError(
                f"{contexto}: el firmware para {fw['modelo_compatible']} no aplica al modelo {device['modelo']}"
            )

    for device in data["dispositivos"]:
        check_firmware(device["id_firmware"], device, f"dispositivo {device['id_dispositivo']}")
        if not device["numero_serie"].startswith("SIM-"):
            raise SeedError(f"dispositivo {device['id_dispositivo']}: el número de serie sintético debe empezar con SIM-")

    for test in data["pruebas"]:
        device = devices.get(test["id_dispositivo"])
        contexto = f"prueba {test['id_prueba']}"
        if device is None:
            raise SeedError(f"{contexto}: dispositivo inexistente")
        check_firmware(test["id_firmware"], device, contexto)
        if test["fecha_prueba"] < device["fecha_alta"]:
            raise SeedError(f"{contexto}: la fecha es anterior al alta del dispositivo")
        rate = test["rendimiento_kbps"]
        if rate is not None and rate > MAX_UL_KBPS:
            raise SeedError(f"{contexto}: {rate} kbps supera el máximo de subida del módulo ({MAX_UL_KBPS} kbps)")
        if not test["observaciones"].startswith("[SINTÉTICO]"):
            raise SeedError(f"{contexto}: las observaciones sintéticas deben empezar con [SINTÉTICO]")

    for incident in data["incidentes"]:
        device = devices.get(incident["id_dispositivo"])
        contexto = f"incidente {incident['id_incidente']}"
        if device is None:
            raise SeedError(f"{contexto}: dispositivo inexistente")
        if incident["fecha_apertura"][:10] < device["fecha_alta"]:
            raise SeedError(f"{contexto}: la apertura es anterior al alta del dispositivo")
        if incident["estado"] in ("resuelto", "cerrado") and not incident["fecha_cierre"]:
            raise SeedError(f"{contexto}: un incidente {incident['estado']} necesita fecha_cierre")
        if incident["estado"] in ("abierto", "en_analisis") and incident["fecha_cierre"]:
            raise SeedError(f"{contexto}: un incidente {incident['estado']} no puede tener fecha_cierre")


def seed_database(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, int]:
    """Inserta los datos en una única transacción y devuelve la cantidad de filas por tabla."""
    validate_seed(data)
    counts: dict[str, int] = {}
    with conn:  # commit al salir; rollback si hay excepción
        for table in TABLE_ORDER:
            rows = data[table]
            if not rows:
                counts[table] = 0
                continue
            columns = list(rows[0].keys())
            sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(':' + c for c in columns)})"
            conn.executemany(sql, rows)
            counts[table] = len(rows)
    return counts

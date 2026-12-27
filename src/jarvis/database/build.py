"""Construye `data/jarvis.sqlite` desde las migraciones y el seed sintético.

Uso:  python -m jarvis.database.build [--db RUTA] [--seed RUTA] [--force]

La base se genera en un archivo temporal, se verifica (integridad y claves foráneas) y recién entonces
reemplaza al destino. Sin `--force` no sobrescribe una base existente.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

from jarvis.database.connection import DEFAULT_DB_PATH, connect
from jarvis.database.migrate import apply_migrations
from jarvis.database.seed import TABLE_ORDER, load_seed, seed_database


class BuildError(Exception):
    """No se pudo construir la base."""


def build_database(
    db_path: Path | str | None = None,
    seed_path: Path | str | None = None,
    *,
    overwrite: bool = False,
) -> dict[str, int]:
    """Crea la base y devuelve las filas por tabla."""
    target = Path(db_path) if db_path else DEFAULT_DB_PATH
    if target.exists() and not overwrite:
        raise BuildError(f"Ya existe {target}. Usar --force para reconstruirla.")
    target.parent.mkdir(parents=True, exist_ok=True)

    data = load_seed(seed_path)
    tmp = target.with_name(target.name + ".tmp")
    tmp.unlink(missing_ok=True)
    conn = connect(tmp)
    try:
        apply_migrations(conn)
        counts = seed_database(conn, data)
        _verify(conn)
    except Exception:
        conn.close()
        tmp.unlink(missing_ok=True)
        raise
    conn.close()
    os.replace(tmp, target)
    return counts


def _verify(conn: sqlite3.Connection) -> None:
    result = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if result != "ok":
        raise BuildError(f"integrity_check falló: {result}")
    violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise BuildError(f"Violaciones de clave foránea: {len(violations)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Construye la base operativa data/jarvis.sqlite")
    parser.add_argument("--db", help="Ruta de la base a crear (por defecto data/jarvis.sqlite)")
    parser.add_argument("--seed", help="Ruta del JSON de datos (por defecto data/fixtures/operational_seed.json)")
    parser.add_argument("--force", action="store_true", help="Reconstruye la base si ya existe")
    args = parser.parse_args(argv)
    try:
        counts = build_database(args.db, args.seed, overwrite=args.force)
    except Exception as exc:  # error tipado hacia la consola, sin traceback para el usuario
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    destino = Path(args.db) if args.db else DEFAULT_DB_PATH
    print(f"Base creada: {destino}")
    for table in TABLE_ORDER:
        print(f"  {table}: {counts[table]} filas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

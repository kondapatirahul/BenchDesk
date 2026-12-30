import os
import sqlite3
from contextlib import closing
from pathlib import Path


def snapshot(source, destination):
    source = Path(source).resolve()
    destination = Path(destination)
    if not source.is_file():
        raise FileNotFoundError("No desk database found.")
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(descriptor)
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as origin:
            with closing(sqlite3.connect(destination)) as copy:
                origin.backup(copy)
                verify(copy)
    except Exception:
        destination.unlink(missing_ok=True)
        raise


def verify(connection):
    if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Database integrity check failed.")
    if connection.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Dangling database references found.")
    tables = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version > 9:
        raise ValueError("Unsupported backup version.")
    required = {"users", "loans", "assets", "repairs"}
    if version >= 2:
        required.update(
            ("extensions", "favorites", "locations", "repair_log", "session_versions")
        )
    if version >= 3:
        required.add("issues")
    if version >= 4:
        required.add("watches")
    if version >= 5:
        required.add("inspections")
    if version >= 6:
        required.update(("kits", "kit_items"))
    if version >= 7:
        required.update(("kit_batches", "kit_loans"))
    if version >= 8:
        required.update(("access_profiles","procurement","activity","findings"))
    if version >= 9:
        required.update(("desk_reservations", "desk_maintenance", "desk_transfers", "desk_stocktakes", "desk_stocktake_items", "desk_consumables", "desk_supply_requests", "desk_supply_movements", "desk_training"))
    if not required <= tables:
        raise ValueError("Missing desk tables.")
    verify_kits(connection, version)


def verify_kits(connection, version):
    if version < 6:
        return
    invalid = connection.execute("""
        SELECT k.id FROM kits k LEFT JOIN kit_items p ON k.id=p.kit
        GROUP BY k.id HAVING COUNT(p.asset) NOT BETWEEN 2 AND 3 LIMIT 1
    """).fetchone()
    if invalid:
        raise ValueError(f"Invalid component count for kit {invalid[0]}.")

    if version < 7:
        return
    invalid = connection.execute("""
        SELECT b.id FROM kit_batches b LEFT JOIN kit_loans p ON b.id=p.batch
        LEFT JOIN loans l ON l.id=p.loan GROUP BY b.id
        HAVING COUNT(l.id) NOT BETWEEN 2 AND 3 OR COUNT(DISTINCT l.asset)<>COUNT(l.id)
           OR SUM(l.borrower<>b.member OR l.issued<>b.issued)>0
        LIMIT 1
    """).fetchone()
    if invalid:
        raise ValueError(f"Inconsistent kit receipt {invalid[0]}.")


def verify_file(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        verify(connection)
        return connection.execute("PRAGMA user_version").fetchone()[0]

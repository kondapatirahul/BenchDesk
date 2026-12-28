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
    if not {"users", "loans", "assets", "repairs"} <= tables:
        raise ValueError("Missing desk tables.")

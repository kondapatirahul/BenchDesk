"""Shared authorization, input validation and transactional helpers."""
from datetime import date, timedelta
from contextlib import contextmanager
import sqlite3

class OperationError(ValueError):
    """An expected business-rule violation."""

class AccessDenied(OperationError):
    """An operation is not available to this account."""

def require(actor, *roles):
    if not actor or actor["role"] not in roles:
        raise AccessDenied("This role cannot perform that operation.")

def clean(data, key, minimum=1, maximum=250):
    value = data.get(key)
    if not isinstance(value, str):
        raise OperationError(f"{key} is required.")
    value = value.strip()
    if not minimum <= len(value) <= maximum:
        raise OperationError(f"{key} must have {minimum}–{maximum} characters.")
    return value

def integer(data, key, minimum=1, maximum=10000):
    raw = data.get(key)
    if isinstance(raw, bool) or not isinstance(raw, (int, str)):
        raise OperationError(f"{key} must be a whole number.")
    try:
        value = int(raw)
    except (ValueError, TypeError):
        raise OperationError(f"{key} must be a whole number.") from None
    if not minimum <= value <= maximum:
        raise OperationError(f"{key} is outside its allowed range.")
    return value

def identifier(data, key):
    return integer(data, key, 1, 2**63-1)

def choice(data, key, *choices):
    value = data.get(key)
    if value not in choices:
        raise OperationError(f"Invalid {key}.")
    return value

def day(data, key):
    raw = clean(data, key, 10, 10)
    try:
        parsed = date.fromisoformat(raw)
    except ValueError:
        raise OperationError(f"Invalid {key}.") from None
    if parsed.isoformat() != raw:
        raise OperationError(f"Invalid {key}.")
    return parsed

def today():
    return date.today()

def record(conn, table, number):
    # Table names are constants in the calling modules, never form input.
    allowed = {"assets", "desk_reservations", "desk_maintenance", "desk_transfers",
               "desk_stocktakes", "desk_stocktake_items", "desk_consumables",
               "desk_supply_requests", "desk_training"}
    if table not in allowed:
        raise RuntimeError("Unknown internal table")
    row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (number,)).fetchone()
    if row is None:
        raise OperationError("Record was not found.")
    return row

def expect(row, *statuses):
    if row["status"] not in statuses:
        raise OperationError("Record is no longer in the required state.")

def ownership(row, field, actor):
    if row[field] != actor["id"]:
        raise AccessDenied("This record belongs to another account.")

def event(conn, actor, description):
    conn.execute("INSERT INTO activity(actor,event) VALUES(?,?)", (actor["id"], description))

@contextmanager
def transaction(conn):
    # Begin an immediate transaction so availability checks and writes are atomic.
    if conn.in_transaction:
        raise RuntimeError("Operations require an idle connection.")
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise

def occupied(conn, asset):
    return bool(conn.execute(
        "SELECT 1 FROM loans WHERE asset=? AND returned IS NULL", (asset,)
    ).fetchone())

def held(conn, asset):
    return bool(conn.execute("SELECT 1 FROM repairs WHERE asset=?", (asset,)).fetchone())

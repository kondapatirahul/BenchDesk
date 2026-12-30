"""Preventive service planning. Existing repair holds remain the checkout safety mechanism."""
from datetime import timedelta
from .common import *

def schedule(conn, actor, data):
    require(actor, "stock", "tech")
    asset = identifier(data, "asset")
    due = day(data, "due_on")
    if not today() <= due <= today() + timedelta(days=730):
        raise OperationError("Choose a date within the next two years.")
    task = clean(data, "task", 5)
    priority = choice(data, "priority", "Low", "Normal", "High")
    with transaction(conn):
        record(conn, "assets", asset)
        if conn.execute("""SELECT 1 FROM desk_maintenance WHERE asset=? AND due_on=?
            AND task=? AND status IN ('Scheduled','In progress')""", (asset, str(due), task)).fetchone():
            raise OperationError("That service task is already scheduled.")
        number = conn.execute("""INSERT INTO desk_maintenance(asset,opened_by,due_on,task,priority)
            VALUES(?,?,?,?,?)""", (asset,actor["id"],str(due),task,priority)).lastrowid
        event(conn, actor, f"Scheduled maintenance #{number}")
    return number

def begin(conn, actor, data):
    require(actor, "tech")
    number = identifier(data, "id")
    with transaction(conn):
        row = record(conn, "desk_maintenance", number)
        expect(row, "Scheduled")
        if occupied(conn, row["asset"]):
            raise OperationError("Receive the equipment before beginning service.")
        # Use existing repair hold if already present; otherwise create a uniquely labeled hold.
        if held(conn, row["asset"]):
            raise OperationError("Equipment already has a repair hold; resolve that hold first.")
        note = f"Preventive maintenance #{number}"
        conn.execute("INSERT INTO repairs(asset,reason) VALUES(?,?)", (row["asset"], note))
        conn.execute("UPDATE desk_maintenance SET technician=?,status='In progress' WHERE id=?", (actor["id"],number))
        event(conn, actor, f"Started maintenance #{number}")
    return number

def complete(conn, actor, data):
    require(actor, "tech")
    number = identifier(data, "id")
    result = clean(data, "result", 5)
    with transaction(conn):
        row = record(conn, "desk_maintenance", number)
        expect(row, "In progress")
        ownership(row,"technician",actor)
        if occupied(conn,row["asset"]):
            raise OperationError("Equipment is currently on loan.")
        conn.execute("""UPDATE desk_maintenance SET status='Completed',result=?,completed=CURRENT_TIMESTAMP
            WHERE id=?""", (result,number))
        conn.execute("DELETE FROM repairs WHERE asset=? AND reason=?", (row["asset"],f"Preventive maintenance #{number}"))
        event(conn, actor, f"Completed maintenance #{number}")
    return number

def cancel(conn, actor, data):
    require(actor, "stock", "tech")
    number = identifier(data, "id")
    with transaction(conn):
        row = record(conn,"desk_maintenance",number)
        expect(row,"Scheduled")
        conn.execute("UPDATE desk_maintenance SET status='Cancelled' WHERE id=?", (number,))
        event(conn,actor,f"Cancelled maintenance #{number}")
    return number

def rows(conn, actor):
    require(actor,"stock","tech","audit","admin")
    return conn.execute("""SELECT m.id,a.tag,a.title,m.task,m.due_on,m.priority,m.status,m.result,m.completed,
        CASE WHEN m.technician=? THEN 1 ELSE 0 END AS mine
        FROM desk_maintenance m JOIN assets a ON a.id=m.asset ORDER BY m.due_on,m.id""",
        (actor["id"],)).fetchall()

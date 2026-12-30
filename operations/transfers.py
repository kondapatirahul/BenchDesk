"""Approved inventory relocations with stale-location protection."""
from .common import *

def propose(conn, actor, data):
    require(actor, "stock")
    asset = identifier(data, "asset")
    room = clean(data, "room", 1, 50)
    shelf = clean(data, "shelf", 0, 30)
    reason = clean(data, "reason", 5)
    with transaction(conn):
        record(conn,"assets",asset)
        loc = conn.execute("SELECT room,shelf FROM locations WHERE asset=?", (asset,)).fetchone()
        old_room, old_shelf = (loc["room"],loc["shelf"]) if loc else (None,None)
        if (room,shelf) == (old_room,old_shelf or ""):
            raise OperationError("Destination equals the current location.")
        if conn.execute("SELECT 1 FROM desk_transfers WHERE asset=? AND status IN ('Requested','Approved')", (asset,)).fetchone():
            raise OperationError("An active transfer already exists.")
        number = conn.execute("""INSERT INTO desk_transfers(asset,requester,old_room,old_shelf,new_room,new_shelf,reason)
            VALUES(?,?,?,?,?,?,?)""", (asset,actor["id"],old_room,old_shelf,room,shelf,reason)).lastrowid
        event(conn,actor,f"Proposed transfer #{number}")
    return number

def review(conn, actor, data):
    require(actor,"admin")
    number = identifier(data,"id")
    decision = choice(data,"decision","Approved","Declined")
    with transaction(conn):
        row = record(conn,"desk_transfers",number)
        expect(row,"Requested")
        conn.execute("UPDATE desk_transfers SET status=?,reviewed_by=? WHERE id=?", (decision,actor["id"],number))
        event(conn,actor,f"{decision} transfer #{number}")
    return number

def execute_transfer(conn, actor, data):
    require(actor,"stock")
    number = identifier(data,"id")
    with transaction(conn):
        row = record(conn,"desk_transfers",number)
        expect(row,"Approved")
        asset = row["asset"]
        if occupied(conn,asset) or held(conn,asset):
            raise OperationError("Cannot relocate equipment on loan or under repair.")
        loc = conn.execute("SELECT room,shelf FROM locations WHERE asset=?", (asset,)).fetchone()
        actual = (loc["room"],loc["shelf"]) if loc else (None,None)
        if actual != (row["old_room"],row["old_shelf"]):
            raise OperationError("Location has changed since approval. Cancel and propose a new transfer.")
        conn.execute("""INSERT INTO locations(asset,room,shelf) VALUES(?,?,?)
            ON CONFLICT(asset) DO UPDATE SET room=excluded.room,shelf=excluded.shelf""",
            (asset,row["new_room"],row["new_shelf"]))
        conn.execute("UPDATE desk_transfers SET status='Completed',completed=CURRENT_TIMESTAMP WHERE id=?", (number,))
        event(conn,actor,f"Completed transfer #{number}")
    return number

def cancel(conn, actor, data):
    require(actor,"stock")
    number=identifier(data,"id")
    with transaction(conn):
        row=record(conn,"desk_transfers",number)
        expect(row,"Requested","Approved")
        conn.execute("UPDATE desk_transfers SET status='Cancelled' WHERE id=?", (number,))
        event(conn,actor,f"Cancelled transfer #{number}")
    return number

def rows(conn, actor):
    require(actor,"stock","admin","audit")
    return conn.execute("""SELECT t.id,a.tag,a.title,t.old_room,t.old_shelf,t.new_room,t.new_shelf,t.reason,t.status,t.completed
        FROM desk_transfers t JOIN assets a ON a.id=t.asset ORDER BY t.id DESC""").fetchall()

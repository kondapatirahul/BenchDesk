"""Room-based cycle counting with a frozen asset list and auditor review."""
from .common import *

def open_count(conn, actor, data):
    require(actor,"stock")
    room=clean(data,"room",1,50)
    with transaction(conn):
        if conn.execute("SELECT 1 FROM desk_stocktakes WHERE room=? AND status IN ('Counting','Submitted')",(room,)).fetchone():
            raise OperationError("A count is already active for this room.")
        equipment=conn.execute("SELECT asset,shelf FROM locations WHERE room=? ORDER BY asset",(room,)).fetchall()
        if not equipment:
            raise OperationError("No equipment is registered in the selected room.")
        number=conn.execute("INSERT INTO desk_stocktakes(room,opened_by) VALUES(?,?)",(room,actor["id"])).lastrowid
        conn.executemany("INSERT INTO desk_stocktake_items(stocktake,asset,expected_shelf) VALUES(?,?,?)",
            [(number,row["asset"],row["shelf"]) for row in equipment])
        event(conn,actor,f"Opened room count #{number}")
    return number

def observe(conn,actor,data):
    require(actor,"stock")
    number=identifier(data,"id")
    observed=choice(data,"observed","Present","Missing","Moved","On loan")
    note=clean(data,"note",0,250)
    if observed in ("Missing","Moved") and len(note)<5:
        raise OperationError("Add a note explaining the discrepancy.")
    with transaction(conn):
        row=record(conn,"desk_stocktake_items",number)
        parent=record(conn,"desk_stocktakes",row["stocktake"])
        expect(parent,"Counting")
        actual_loan=occupied(conn,row["asset"])
        if (observed=="On loan") != actual_loan:
            raise OperationError("Observation does not match current loan status.")
        conn.execute("""UPDATE desk_stocktake_items SET observed=?,note=?,checked_at=CURRENT_TIMESTAMP
            WHERE id=?""",(observed,note,number))
        event(conn,actor,f"Recorded observation #{number}")
    return number

def submit(conn,actor,data):
    require(actor,"stock")
    number=identifier(data,"id")
    with transaction(conn):
        row=record(conn,"desk_stocktakes",number)
        expect(row,"Counting")
        if conn.execute("SELECT 1 FROM desk_stocktake_items WHERE stocktake=? AND observed='Uncounted'",(number,)).fetchone():
            raise OperationError("Every item must be counted before submission.")
        conn.execute("UPDATE desk_stocktakes SET status='Submitted' WHERE id=?",(number,))
        event(conn,actor,f"Submitted room count #{number}")
    return number

def close(conn,actor,data):
    require(actor,"audit")
    number=identifier(data,"id")
    with transaction(conn):
        row=record(conn,"desk_stocktakes",number)
        expect(row,"Submitted")
        conn.execute("UPDATE desk_stocktakes SET status='Closed',reviewed_by=?,closed=CURRENT_TIMESTAMP WHERE id=?",(actor["id"],number))
        event(conn,actor,f"Closed room count #{number}")
    return number

def rows(conn,actor):
    require(actor,"stock","audit","admin")
    return conn.execute("""SELECT s.id,s.room,s.status,s.created,s.closed,COUNT(i.id) AS items,
        SUM(i.observed='Uncounted') AS remaining,SUM(i.observed IN ('Missing','Moved')) AS discrepancies
        FROM desk_stocktakes s LEFT JOIN desk_stocktake_items i ON i.stocktake=s.id
        GROUP BY s.id ORDER BY s.id DESC""").fetchall()

def items(conn,actor):
    require(actor,"stock","audit","admin")
    return conn.execute("""SELECT i.id,i.stocktake,a.tag,a.title,i.expected_shelf,i.observed,i.note,s.status AS session_status
        FROM desk_stocktake_items i JOIN desk_stocktakes s ON s.id=i.stocktake
        JOIN assets a ON a.id=i.asset ORDER BY i.stocktake DESC,a.tag""").fetchall()

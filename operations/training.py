"""Documented safety induction records, not a substitute for real qualification."""
from datetime import timedelta
from .common import *

def request_training(conn,actor,data):
    require(actor,"member")
    category=clean(data,"category",1,40)
    note=clean(data,"note",5)
    with transaction(conn):
        if not conn.execute("SELECT 1 FROM assets WHERE category=?",(category,)).fetchone():
            raise OperationError("Select a registered equipment category.")
        if conn.execute("SELECT 1 FROM desk_training WHERE member=? AND category=? AND status='Requested'",
                       (actor["id"],category)).fetchone():
            raise OperationError("A training request is already pending.")
        number=conn.execute("INSERT INTO desk_training(member,category,request_note) VALUES(?,?,?)",
            (actor["id"],category,note)).lastrowid
        event(conn,actor,f"Requested safety induction #{number}")
    return number

def assess(conn,actor,data):
    require(actor,"staff")
    number=identifier(data,"id")
    decision=choice(data,"decision","Completed","Declined")
    result=clean(data,"result",5)
    expires=None
    if decision=="Completed":
        expiry=day(data,"expires")
        if not today()<=expiry<=today()+timedelta(days=730):
            raise OperationError("Expiry must be within the next two years.")
        expires=str(expiry)
    with transaction(conn):
        row=record(conn,"desk_training",number)
        expect(row,"Requested")
        conn.execute("""UPDATE desk_training SET status=?,assessed_by=?,result=?,expires=?,
            completed=CASE WHEN ?='Completed' THEN CURRENT_TIMESTAMP ELSE NULL END WHERE id=?""",
            (decision,actor["id"],result,expires,decision,number))
        event(conn,actor,f"{decision} safety induction #{number}")
    return number

def cancel(conn,actor,data):
    require(actor,"member")
    number=identifier(data,"id")
    with transaction(conn):
        row=record(conn,"desk_training",number)
        ownership(row,"member",actor)
        expect(row,"Requested")
        conn.execute("UPDATE desk_training SET status='Cancelled' WHERE id=?",(number,))
        event(conn,actor,f"Cancelled safety induction #{number}")
    return number

def rows(conn,actor):
    require(actor,"member","staff","audit","admin")
    where=" WHERE member=?" if actor["role"]=="member" else ""
    args=(actor["id"],) if where else ()
    return conn.execute("SELECT id,category,request_note,status,result,expires,completed FROM desk_training"+where+" ORDER BY id DESC",args).fetchall()

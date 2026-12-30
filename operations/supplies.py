"""Consumable inventory, member requests and atomic issue accounting."""
from .common import *

def add_item(conn,actor,data):
    require(actor,"stock")
    sku=clean(data,"sku",1,30)
    title=clean(data,"title",1,80)
    unit=clean(data,"unit",1,20)
    threshold=integer(data,"reorder_at",0,100000)
    with transaction(conn):
        if conn.execute("SELECT 1 FROM desk_consumables WHERE sku=? COLLATE NOCASE",(sku,)).fetchone():
            raise OperationError("Supply SKU already exists.")
        number=conn.execute("INSERT INTO desk_consumables(sku,title,unit,reorder_at) VALUES(?,?,?,?)",
            (sku,title,unit,threshold)).lastrowid
        event(conn,actor,f"Registered consumable #{number}")
    return number

def receive(conn,actor,data):
    require(actor,"stock")
    number=identifier(data,"id")
    qty=integer(data,"quantity",1,10000)
    reason=clean(data,"reason",5)
    with transaction(conn):
        row=record(conn,"desk_consumables",number)
        if row["available"]+qty>1000000:
            raise OperationError("Stock quantity limit exceeded.")
        conn.execute("UPDATE desk_consumables SET available=available+? WHERE id=?",(qty,number))
        conn.execute("INSERT INTO desk_supply_movements(item,actor,delta,reason) VALUES(?,?,?,?)",
            (number,actor["id"],qty,reason))
        event(conn,actor,f"Received supply #{number}")
    return number

def request_supply(conn,actor,data):
    require(actor,"member")
    item=identifier(data,"item")
    qty=integer(data,"quantity",1,10000)
    purpose=clean(data,"purpose",5)
    with transaction(conn):
        record(conn,"desk_consumables",item)
        number=conn.execute("INSERT INTO desk_supply_requests(item,member,quantity,purpose) VALUES(?,?,?,?)",
            (item,actor["id"],qty,purpose)).lastrowid
        event(conn,actor,f"Requested supplies #{number}")
    return number

def decide(conn,actor,data):
    require(actor,"staff")
    number=identifier(data,"id")
    decision=choice(data,"decision","Issued","Declined")
    with transaction(conn):
        row=record(conn,"desk_supply_requests",number)
        expect(row,"Requested")
        if decision=="Issued":
            updated=conn.execute("UPDATE desk_consumables SET available=available-? WHERE id=? AND available>=?",
                (row["quantity"],row["item"],row["quantity"]))
            if updated.rowcount!=1:
                raise OperationError("Not enough stock to issue this request.")
            conn.execute("INSERT INTO desk_supply_movements(item,actor,request_id,delta,reason) VALUES(?,?,?,?,?)",
                (row["item"],actor["id"],number,-row["quantity"],"Member supply issue"))
        conn.execute("""UPDATE desk_supply_requests SET status=?,reviewed_by=?,
            issued=CASE WHEN ?='Issued' THEN CURRENT_TIMESTAMP ELSE NULL END WHERE id=?""",
            (decision,actor["id"],decision,number))
        event(conn,actor,f"{decision} supply request #{number}")
    return number

def cancel(conn,actor,data):
    require(actor,"member")
    number=identifier(data,"id")
    with transaction(conn):
        row=record(conn,"desk_supply_requests",number)
        ownership(row,"member",actor)
        expect(row,"Requested")
        conn.execute("UPDATE desk_supply_requests SET status='Cancelled' WHERE id=?",(number,))
        event(conn,actor,f"Cancelled supply request #{number}")
    return number

def items(conn,actor):
    require(actor,"member","staff","stock","audit","admin")
    return conn.execute("SELECT id,sku,title,unit,available,reorder_at FROM desk_consumables ORDER BY sku").fetchall()

def rows(conn,actor):
    require(actor,"member","staff","stock","audit","admin")
    where=" WHERE r.member=?" if actor["role"]=="member" else ""
    args=(actor["id"],) if where else ()
    return conn.execute("""SELECT r.id,c.sku,c.title,c.unit,r.quantity,r.purpose,r.status,r.issued
        FROM desk_supply_requests r JOIN desk_consumables c ON c.id=r.item"""+where+" ORDER BY r.id DESC",args).fetchall()

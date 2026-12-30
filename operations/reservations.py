"""Calendar reservation requests and staff approval."""
from datetime import timedelta
from .common import *

def request_reservation(conn, actor, data):
    require(actor, "member")
    asset_id = identifier(data, "asset")
    start = day(data, "starts")
    end = day(data, "ends")
    if start < today() or start > today() + timedelta(days=180):
        raise OperationError("Start must be within the next 180 days.")
    if end < start or end > start + timedelta(days=13):
        raise OperationError("Choose a reservation of 1–14 days.")
    purpose = clean(data, "purpose", 5)
    with transaction(conn):
        record(conn, "assets", asset_id)
        duplicate = conn.execute("""SELECT 1 FROM desk_reservations
            WHERE member=? AND asset=? AND status IN ('Requested','Approved')
            AND starts<=? AND ends>=?""", (actor["id"], asset_id, str(end), str(start))).fetchone()
        if duplicate:
            raise OperationError("An overlapping request already exists.")
        number = conn.execute("""INSERT INTO desk_reservations(asset,member,starts,ends,purpose)
            VALUES(?,?,?,?,?)""", (asset_id, actor["id"], str(start), str(end), purpose)).lastrowid
        event(conn, actor, f"Requested reservation #{number}")
    return number

def review(conn, actor, data):
    require(actor, "staff")
    number = identifier(data, "id")
    decision = choice(data, "decision", "Approved", "Declined")
    note = clean(data, "note", 3)
    with transaction(conn):
        row = record(conn, "desk_reservations", number)
        expect(row, "Requested")
        if decision == "Approved":
            if row["starts"] < str(today()):
                raise OperationError("Reservation start has already passed.")
            if held(conn, row["asset"]):
                raise OperationError("Equipment is under repair.")
            overlap = conn.execute("""SELECT 1 FROM desk_reservations
                WHERE asset=? AND status='Approved' AND id<>? AND starts<=? AND ends>=?""",
                (row["asset"], number, row["ends"], row["starts"])).fetchone()
            loan = conn.execute("""SELECT 1 FROM loans WHERE asset=? AND returned IS NULL
                AND (due>=? OR due<?) AND issued<=?""",
                (row["asset"], row["starts"], str(today()), row["ends"])).fetchone()
            if overlap or loan:
                raise OperationError("The equipment is not available for this reservation.")
        conn.execute("""UPDATE desk_reservations SET status=?,reviewed_by=?,decision_note=?,
            updated=CURRENT_TIMESTAMP WHERE id=?""", (decision, actor["id"], note, number))
        event(conn, actor, f"{decision} reservation #{number}")
    return number

def cancel(conn, actor, data):
    require(actor, "member", "staff")
    number = identifier(data, "id")
    with transaction(conn):
        row = record(conn, "desk_reservations", number)
        if actor["role"] == "member":
            ownership(row, "member", actor)
        expect(row, "Requested", "Approved")
        conn.execute("UPDATE desk_reservations SET status='Cancelled',updated=CURRENT_TIMESTAMP WHERE id=?", (number,))
        event(conn, actor, f"Cancelled reservation #{number}")
    return number

def fulfill(conn, actor, data):
    require(actor, "staff")
    number = identifier(data, "id")
    with transaction(conn):
        row = record(conn, "desk_reservations", number)
        expect(row, "Approved")
        now = str(today())
        if not row["starts"] <= now <= row["ends"]:
            raise OperationError("Reservation is not in its active date window.")
        loan = conn.execute("""SELECT 1 FROM loans WHERE asset=? AND borrower=?
            AND returned IS NULL AND issued>=? AND issued<=?""",
            (row["asset"], row["member"], row["starts"], now)).fetchone()
        if not loan:
            raise OperationError("Record a matching checkout first.")
        conn.execute("UPDATE desk_reservations SET status='Fulfilled',updated=CURRENT_TIMESTAMP WHERE id=?", (number,))
        event(conn, actor, f"Fulfilled reservation #{number}")
    return number

def rows(conn, actor):
    require(actor, "member", "staff")
    where = " WHERE r.member=?" if actor["role"] == "member" else ""
    args = (actor["id"],) if where else ()
    return conn.execute("""SELECT r.id,a.tag,a.title,r.starts,r.ends,r.purpose,r.status,r.decision_note
        FROM desk_reservations r JOIN assets a ON a.id=r.asset""" + where +
        " ORDER BY r.starts,r.id DESC", args).fetchall()

from datetime import date, timedelta
import sqlite3
from flask import g, request, render_template, flash, redirect, abort


def parts(conn, name, tags):
    if not 2 <= len(name) <= 60:
        raise ValueError("Choose a name with 2–60 characters.")
    codes = [code.strip().upper() for code in tags.split(",")]
    if len(codes) not in (2, 3) or len(set(codes)) != len(codes) or not all(codes):
        raise ValueError("Enter two or three distinct asset tags.")
    found = []
    for code in codes:
        row = conn.execute("SELECT id FROM assets WHERE tag=?", (code,)).fetchone()
        if row is None:
            raise ValueError("Unknown asset tag: " + code)
        found.append(row[0])
    return found


def notice(message):
    flash(message)
    return redirect("/kits", code=303)


def revision():
    value = request.form.get("revision", "")
    if not value.isascii() or not value.isdecimal() or len(value) > 12:
        abort(400)
    return int(value)


def replace_parts(conn, kit, version, name, tags):
    assets = parts(conn, name, tags)
    changed = conn.execute(
        """
        UPDATE kits SET name=?,revision=revision+1 WHERE id=? AND revision=? AND archived=0
    """,
        (name, kit, version),
    )
    if not changed.rowcount:
        raise ValueError("Kit changed. Refresh and try again.")
    conn.execute("DELETE FROM kit_items WHERE kit=?", (kit,))
    conn.executemany("INSERT INTO kit_items VALUES(?,?)", [(kit, a) for a in assets])


def checkout(conn, kit, version, member):
    today = date.today()
    due = (today + timedelta(days=7)).isoformat()
    batch = conn.execute(
        """
        INSERT INTO kit_batches(kit,label,member,issued)
        SELECT id,name,?,? FROM kits WHERE id=? AND revision=? AND archived=0
    """,
        (member, today.isoformat(), kit, version),
    )
    if not batch.rowcount:
        raise ValueError("Kit changed. Review its contents.")
    assets = conn.execute(
        "SELECT asset FROM kit_items WHERE kit=? ORDER BY asset", (kit,)
    ).fetchall()
    if len(assets) not in (2, 3):
        raise ValueError("Incomplete kit.")
    for row in assets:
        loan = conn.execute(
            "INSERT INTO loans(asset,borrower,issued,due) VALUES(?,?,?,?)",
            (row["asset"], member, today.isoformat(), due),
        )
        conn.execute(
            "INSERT INTO kit_loans(loan,batch) VALUES(?,?)",
            (loan.lastrowid, batch.lastrowid),
        )
    return batch.lastrowid


def receipt_data(conn, batch):
    header = conn.execute(
        """
        SELECT b.*,u.name AS borrower FROM kit_batches b JOIN users u ON b.member=u.id
        WHERE b.id=? AND (b.member=? OR ?=1)
    """,
        (batch, g.user["id"], g.user["staff"]),
    ).fetchone()
    if not header:
        abort(404)
    pieces = conn.execute(
        """
        SELECT l.*,a.tag,a.title,e.renewed FROM kit_loans kl
        JOIN loans l ON kl.loan=l.id JOIN assets a ON a.id=l.asset
        LEFT JOIN extensions e ON e.loan=l.id WHERE kl.batch=? ORDER BY a.tag
    """,
        (batch,),
    ).fetchall()
    return header, pieces


def receive_kit(conn, batch, tags):
    conn.execute("BEGIN IMMEDIATE")
    _, pieces = receipt_data(conn, batch)
    pending = {p["tag"] for p in pieces if not p["returned"]}
    supplied = [tag.strip().upper() for tag in tags.split(",")]
    if not pending or len(supplied) != len(pending) or set(supplied) != pending:
        return False
    result = conn.execute(
        """
        UPDATE loans SET returned=? WHERE returned IS NULL
        AND id IN (SELECT loan FROM kit_loans WHERE batch=?)
    """,
        (date.today().isoformat(), batch),
    )
    if result.rowcount != len(pending):
        raise ValueError("Receipt changed.")
    return True


def renew_batch(conn, batch):
    conn.execute("BEGIN IMMEDIATE")
    header, parts = receipt_data(conn, batch)
    if header["member"] != g.user["id"]:
        abort(403)
    pending = [p for p in parts if not p["returned"]]
    today = date.today().isoformat()
    if not pending or any(p["renewed"] or p["due"] < today for p in pending):
        return False
    conn.executemany(
        "INSERT INTO extensions(loan,original_due,renewed) VALUES(?,?,?)",
        [(p["id"], p["due"], today) for p in pending],
    )
    return True


def circulation(conn):
    return conn.execute("""
        SELECT k.name,CASE WHEN k.archived THEN 'Archived' ELSE 'Active' END AS status,
               COUNT(DISTINCT b.id) AS batches,COUNT(DISTINCT b.member) AS borrowers,
               COUNT(l.id) AS issued,COUNT(l.id)-COUNT(l.returned) AS outstanding,
               COUNT(DISTINCT CASE WHEN l.returned IS NULL THEN b.id END) AS open_batches
        FROM kits k LEFT JOIN kit_batches b ON b.kit=k.id
        LEFT JOIN kit_loans kl ON kl.batch=b.id LEFT JOIN loans l ON l.id=kl.loan
        GROUP BY k.id ORDER BY batches DESC,k.name
    """)


def install(app, db, require, spreadsheet_cell):
    @app.get("/kits")
    def kits():
        require()
        rows = db().execute("""
            SELECT k.*,a.tag,a.title,
            CASE WHEN r.asset IS NOT NULL THEN 'Under repair' WHEN l.id IS NOT NULL THEN 'On loan'
            ELSE 'Available' END AS state FROM kits k JOIN kit_items p ON p.kit=k.id
            JOIN assets a ON a.id=p.asset
            LEFT JOIN loans l ON l.asset=a.id AND l.returned IS NULL
            LEFT JOIN repairs r ON r.asset=a.id WHERE k.archived=0
            ORDER BY k.name,a.tag
        """)
        query = request.args.get("q", "").strip().casefold()
        groups = {}
        for row in rows:
            groups.setdefault(row["id"], []).append(row)
        matched = []
        only_ready = request.args.get("ready") == "1"
        for group in groups.values():
            if only_ready and any(part["state"] != "Available" for part in group):
                continue
            if any(
                query in part[key].casefold()
                for part in group
                for key in ("name", "title", "tag")
            ):
                matched.extend(group)
        return render_template("kits.html", rows=matched)

    @app.post("/kits")
    def create_kit():
        require(staff=True)
        name = request.form["name"].strip()
        try:
            with db() as conn:
                assets = parts(conn, name, request.form["tags"])
                kit = conn.execute(
                    "INSERT INTO kits(name) VALUES(?)", (name,)
                ).lastrowid
                conn.executemany(
                    "INSERT INTO kit_items VALUES(?,?)", [(kit, a) for a in assets]
                )
        except ValueError as error:
            return notice(str(error))
        except sqlite3.IntegrityError:
            return notice("That kit name is in use.")
        return notice("Kit created.")

    @app.post("/kits/<int:kit>/edit")
    def edit_kit(kit):
        require(staff=True)
        try:
            with db() as conn:
                replace_parts(
                    conn,
                    kit,
                    revision(),
                    request.form["name"].strip(),
                    request.form["tags"],
                )
        except ValueError as error:
            return notice(str(error))
        except sqlite3.IntegrityError:
            return notice("That kit name is in use.")
        return notice("Kit updated.")

    @app.post("/kits/<int:kit>/borrow")
    def borrow_kit(kit):
        require()
        try:
            with db() as conn:
                batch = checkout(conn, kit, revision(), g.user["id"])
        except ValueError as error:
            return notice(str(error))
        except sqlite3.IntegrityError as error:
            reason = {
                "capacity": "Not enough borrowing slots.",
                "overdue": "Return overdue items first.",
            }
            return notice(reason.get(str(error), "One or more items are unavailable."))
        flash("Kit checked out.")
        return redirect(f"/kits/receipts/{batch}", code=303)

    @app.get("/kits/receipts/<int:batch>")
    def kit_receipt(batch):
        require()
        header, pieces = receipt_data(db(), batch)
        return render_template(
            "receipt.html", batch=header, pieces=pieces, today=date.today().isoformat()
        )

    @app.get("/kits/receipts")
    def kit_receipts():
        require()
        before = request.args.get("before", "9223372036854775807")
        if (
            not before.isascii()
            or not before.isdecimal()
            or len(before) > 19
            or int(before) > 2**63 - 1
        ):
            abort(400)
        rows = (
            db()
            .execute(
                """
            SELECT b.*,u.name AS borrower,COUNT(*) AS total,COUNT(l.returned) AS received
            FROM kit_batches b JOIN users u ON u.id=b.member JOIN kit_loans k ON k.batch=b.id
            JOIN loans l ON l.id=k.loan WHERE b.id<? AND (b.member=? OR ?=1)
            GROUP BY b.id ORDER BY b.id DESC LIMIT 21
        """,
                (int(before), g.user["id"], g.user["staff"]),
            )
            .fetchall()
        )
        return render_template("receipts.html", rows=rows[:20], more=len(rows) > 20)

    @app.post("/kits/receipts/<int:batch>/return")
    def return_kit(batch):
        require(staff=True)
        with db() as conn:
            done = receive_kit(conn, batch, request.form["tags"])
        flash("Kit received." if done else "Enter each outstanding tag exactly once.")
        return redirect(f"/kits/receipts/{batch}", code=303)

    @app.post("/kits/receipts/<int:batch>/renew")
    def extend_kit(batch):
        require()
        with db() as conn:
            done = renew_batch(conn, batch)
        flash(
            "Kit extended by seven days."
            if done
            else "One or more pieces cannot be renewed."
        )
        return redirect(f"/kits/receipts/{batch}", code=303)

    @app.post("/kits/<int:kit>/status")
    def kit_status(kit):
        require(staff=True)
        action = request.form["action"]
        if action not in ("archive", "restore"):
            abort(400)
        target = int(action == "archive")
        with db() as conn:
            result = conn.execute(
                """
                UPDATE kits SET archived=?,revision=revision+1
                WHERE id=? AND archived<>? AND revision=?
            """,
                (target, kit, target, revision()),
            )
        if not result.rowcount:
            return notice("Kit changed. Reload the list.")
        return notice("Kit archived." if target else "Kit restored.")

    @app.get("/kits/archive")
    def archived_kits():
        require(staff=True)
        rows = db().execute("""
            SELECT k.*,count(p.asset) AS total FROM kits k JOIN kit_items p ON p.kit=k.id
            WHERE k.archived=1 GROUP BY k.id ORDER BY k.name
        """)
        return render_template("archived.html", rows=rows)

    @app.get("/kits/usage")
    def kit_usage():
        require(staff=True)
        return render_template("kit_usage.html", rows=circulation(db()))

    @app.get("/kits/usage.csv")
    def kit_export():
        import csv
        import io
        from flask import Response

        require(staff=True)
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "Kit",
                "Status",
                "Checkouts",
                "Borrowers",
                "Issued pieces",
                "Outstanding pieces",
                "Open checkouts",
            ]
        )
        for row in circulation(db()):
            writer.writerow([spreadsheet_cell(cell) for cell in row])
        return Response(
            buffer.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=kit-usage.csv"},
        )

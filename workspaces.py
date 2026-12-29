"""Specialist accounts and shared operational workflows."""

import csv
import io
import secrets
import sqlite3
import click
from flask import Response, abort, flash, g, redirect, render_template, request

ROLES = {
    "member": ("Member", "Borrow equipment, renew loans and track due dates."),
    "staff": (
        "Lending staff",
        "Receive returns, manage kits and review lending activity.",
    ),
    "stock": (
        "Inventory manager",
        "Move equipment, check shelves and request purchases.",
    ),
    "tech": ("Technician", "Claim equipment faults, manage repairs and close cases."),
    "audit": (
        "Auditor",
        "Review inspections, report discrepancies and export evidence.",
    ),
    "admin": (
        "Administrator",
        "Manage access, approve purchases and respond to audit findings.",
    ),
}
ACCESS = {
    "stock": {"add_asset", "location", "inspect_asset", "purchase", "receive_stock"},
    "tech": {"assignment", "close_issue", "issue_hold", "restore", "repair"},
    "audit": {"audit_export", "flag_asset"},
    "admin": {"provision", "toggle", "decision", "resolve"},
}
USER_QUERY = """SELECT users.id,users.name,users.staff,COALESCE(v.version,0) AS version,
 COALESCE(p.role,CASE WHEN users.staff=1 THEN 'staff' ELSE 'member' END) AS role
 FROM users LEFT JOIN session_versions v ON v.member=users.id
 LEFT JOIN access_profiles p ON p.member=users.id"""


def install_workspaces(
    app, db, create_user, asset_fields, inspection_rows, spreadsheet_cell
):
    app.jinja_env.globals["roles"] = ROLES

    @app.cli.command("create-admin")
    @click.argument("name")
    @click.password_option()
    def create_admin(name, password):
        try:
            create_user(name, password, role="admin")
        except ValueError as error:
            raise click.ClickException(str(error)) from error
        click.echo("Administrator created.")

    @app.cli.command("demo-accounts")
    def demos():
        """Create optional local accounts. Never replace existing passwords."""
        for role in ROLES:
            username = "demo_" + role
            password = secrets.token_urlsafe(10)
            try:
                create_user(username, password, role=role)
            except ValueError:
                click.echo(f"Skipped existing {username}")
            else:
                click.echo(f"{username}   {password}")

    def guard(role):
        if not g.user or g.user["role"] != role:
            abort(403)

    def log(event):
        db().execute(
            "INSERT INTO activity(actor,event) VALUES(?,?)", (g.user["id"], event)
        )

    def done(text):
        flash(text)
        return redirect("/dashboard", code=303)

    @app.get("/login/<role>")
    def role_login(role):
        if role not in ROLES:
            abort(404)
        if g.user:
            return redirect("/dashboard")
        return render_template("account.html", signup=False, selected=role)

    @app.get("/work/<role>")
    def workspace(role):
        if role not in ACCESS:
            abort(404)
        guard(role)
        conn = db()
        data = {}
        if role == "admin":
            data["accounts"] = conn.execute(
                """SELECT u.name,u.id,p.role,p.disabled FROM users u
                JOIN access_profiles p ON p.member=u.id ORDER BY u.name"""
            ).fetchall()
        if role in ("stock", "tech"):
            data["assets"] = conn.execute(
                """SELECT a.*,loc.room,loc.shelf,r.reason,l.id AS loan
               FROM assets a LEFT JOIN locations loc ON loc.asset=a.id
               LEFT JOIN repairs r ON r.asset=a.id LEFT JOIN loans l ON l.asset=a.id AND l.returned IS NULL
               ORDER BY a.tag"""
            ).fetchall()
        if role == "tech":
            data["cases"] = conn.execute(
                """SELECT i.*,a.tag,a.title,r.asset AS held
               FROM issues i JOIN assets a ON i.asset=a.id LEFT JOIN repairs r ON i.asset=r.asset
               WHERE i.closed IS NULL AND (i.owner IS NULL OR i.owner=?) ORDER BY i.id""",
                (g.user["id"],),
            ).fetchall()
        if role in ("stock", "admin"):
            data["orders"] = conn.execute(
                "SELECT * FROM procurement ORDER BY id DESC"
            ).fetchall()
        if role in ("audit", "admin"):
            data["findings"] = conn.execute(
                "SELECT f.*,a.tag FROM findings f JOIN assets a ON a.id=f.asset ORDER BY f.id DESC"
            ).fetchall()
            data["events"] = conn.execute(
                """SELECT a.event,a.created,u.name FROM activity a
              JOIN users u ON u.id=a.actor ORDER BY a.id DESC LIMIT 50"""
            ).fetchall()
        if role == "audit":
            data["checks"] = list(inspection_rows(request.args.get("q", "")))
        return render_template("workspace.html", role=role, **data)

    @app.post("/accounts")
    def provision():
        guard("admin")
        try:
            create_user(
                request.form["name"].strip(),
                request.form["password"],
                role=request.form["role"],
                actor=g.user["id"],
            )
        except ValueError as error:
            return done(str(error))
        return done("Account created.")

    @app.post("/accounts/<int:uid>/status")
    def toggle(uid):
        guard("admin")
        if uid == g.user["id"] or request.form["disabled"] not in ("1", "0"):
            abort(400)
        disabled = int(request.form["disabled"])
        with db() as conn:
            if not conn.execute(
                "UPDATE access_profiles SET disabled=? WHERE member=? AND disabled<>? AND role!='admin'",
                (disabled, uid, disabled),
            ).rowcount:
                abort(409)
            conn.execute(
                """INSERT INTO session_versions(member,version) VALUES(?,1)
                ON CONFLICT(member) DO UPDATE SET version=version+1""",
                (uid,),
            )
            if disabled:
                conn.execute(
                    "UPDATE issues SET owner=NULL WHERE owner=? AND closed IS NULL",
                    (uid,),
                )
            log(f"{'Suspended' if disabled else 'Reactivated'} account #{uid}")
        return done("Access updated.")

    @app.post("/purchases")
    def purchase():
        guard("stock")
        values = [
            request.form[k].strip() for k in ("item", "category", "justification")
        ]
        if any(not 1 <= len(v) <= limit for v, limit in zip(values, (80, 40, 250))):
            abort(400)
        with db() as conn:
            order = conn.execute(
                "INSERT INTO procurement(requester,item,category,justification) VALUES(?,?,?,?)",
                (g.user["id"], *values),
            )
            log(f"Requested purchase #{order.lastrowid}")
        return done("Submitted for approval.")

    @app.post("/purchases/<int:number>/decision")
    def decision(number):
        guard("admin")
        status = request.form["status"]
        if status not in ("Approved", "Declined"):
            abort(400)
        with db() as conn:
            if not conn.execute(
                "UPDATE procurement SET status=?,decided_by=? WHERE id=? AND status='Pending'",
                (status, g.user["id"], number),
            ).rowcount:
                abort(409)
            log(f"{status} purchase #{number}")
        return done(status)

    @app.post("/purchases/<int:number>/receive")
    def receive_stock(number):
        guard("stock")
        try:
            with db() as conn:
                conn.execute("BEGIN IMMEDIATE")
                order = conn.execute(
                    "SELECT * FROM procurement WHERE id=? AND status='Approved'",
                    (number,),
                ).fetchone()
                if not order:
                    abort(409)
                values = asset_fields(
                    dict(
                        tag=request.form["tag"],
                        title=order["item"],
                        category=order["category"],
                    )
                )
                asset = conn.execute(
                    "INSERT INTO assets(tag,title,category) VALUES(?,?,?)", values
                )
                conn.execute(
                    "UPDATE procurement SET asset=?,status='Received' WHERE id=?",
                    (asset.lastrowid, number),
                )
                log(f"Received purchase #{number} as {values[0]}")
        except ValueError as error:
            return done(str(error))
        except sqlite3.IntegrityError:
            return done("Tag already in use. Choose another tag.")
        return done("Equipment added to inventory.")

    @app.post("/findings")
    def flag_asset():
        guard("audit")
        note = request.form["note"].strip()
        tag = request.form["tag"].strip().upper()
        if not 1 <= len(note) <= 300:
            abort(400)
        try:
            with db() as conn:
                conn.execute(
                    "INSERT INTO findings(auditor,asset,note) VALUES(?,(SELECT id FROM assets WHERE tag=?),?)",
                    (g.user["id"], tag, note),
                )
                log(f"Flagged {tag} for review")
        except sqlite3.IntegrityError:
            return done("Check the tag or existing open finding.")
        return done("Finding sent to administrator.")

    @app.post("/findings/<int:number>/resolve")
    def resolve(number):
        guard("admin")
        note = request.form["outcome"].strip()
        if not 1 <= len(note) <= 300:
            abort(400)
        with db() as conn:
            if not conn.execute(
                "UPDATE findings SET outcome=?,closed_by=? WHERE id=? AND outcome IS NULL",
                (note, g.user["id"], number),
            ).rowcount:
                abort(409)
            log(f"Resolved finding #{number}")
        return done("Resolution recorded.")

    @app.get("/audit.csv")
    def audit_export():
        guard("audit")
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(
            [
                "Tag",
                "Equipment",
                "Expected room",
                "Observed room",
                "Inspection UTC",
                "Inspector",
                "Outcome",
            ]
        )
        for row in inspection_rows(request.args.get("q", "")):
            writer.writerow([spreadsheet_cell(value) for value in row])
        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=review.csv"},
        )

import os
import secrets
import sqlite3
from pathlib import Path

from urllib.parse import urlencode

from flask import Flask, g, render_template, url_for

app = Flask(__name__)
instance = Path(app.instance_path)
instance.mkdir(exist_ok=True)
key = instance / "secret"
if not key.exists():
    try:
        with key.open("xb") as out:
            out.write(secrets.token_bytes(32))
    except FileExistsError:
        pass
app.config.update(
    SECRET_KEY=key.read_bytes(),
    DATABASE=instance / "desk.db",
    MAX_CONTENT_LENGTH=32768,
    SESSION_COOKIE_SAMESITE="Lax",
)


def db():
    if "conn" not in g:
        g.conn = sqlite3.connect(app.config["DATABASE"])
        g.conn.row_factory = sqlite3.Row
        g.conn.create_function(
            "unicode_casefold",
            1,
            lambda value: value.casefold() if isinstance(value, str) else "",
        )
        g.conn.execute("PRAGMA foreign_keys=ON")
        version = g.conn.execute("PRAGMA user_version").fetchone()[0]
        if version > 9:
            raise RuntimeError("This database requires a newer BenchDesk release.")
        if version < 9:
            schema = Path(app.root_path, "schema.sql").read_text()
            g.conn.executescript(
                "BEGIN IMMEDIATE;\n" + schema + "\nPRAGMA user_version=9;\nCOMMIT;"
            )
    return g.conn


@app.teardown_appcontext
def close(error):
    if "conn" in g:
        g.conn.close()


@app.get("/health")
def health():
    return {"ready": db().execute("SELECT 1").fetchone()[0] == 1}


@app.get("/")
def index():
    if not g.user:
        return render_template("landing.html")
    loans = active() if g.user else []
    overdue_only = request.args.get("overdue_only") == "1"
    due_today = request.args.get("due_today") == "1"
    loan_statuses = set()
    if overdue_only:
        loan_statuses.add("Overdue")
    if due_today:
        loan_statuses.add("Due today")
    shown_loans = (
        [loan for loan in loans if loan["status"] in loan_statuses]
        if loan_statuses
        else loans
    )
    loan_sort = request.args.get("loan_sort", "")
    loan_sort = loan_sort if loan_sort == "due_desc" else ""
    loan_filter_keys = {"overdue_only", "due_today", "loan_sort"}
    other_args = [
        (k, v) for k, v in request.args.items(multi=True) if k not in loan_filter_keys
    ]
    reset_loans_url = url_for("index") + (
        f"?{urlencode(other_args)}" if other_args else ""
    )
    return render_template(
        "home.html",
        ready=ready_watches(g.user["id"]) if g.user else [],
        categories=(
            db().execute("SELECT DISTINCT category FROM assets ORDER BY category")
            if g.user
            else []
        ),
        loans=loans,
        shown_loans=shown_loans,
        overdue_only=overdue_only,
        due_today=due_today,
        loan_sort=loan_sort,
        reset_loans_url=reset_loans_url,
        assets=catalog() if g.user else [],
    )


import re
import click
from flask import abort, request, session, flash, redirect
from werkzeug.security import generate_password_hash, check_password_hash


def create_user(name, password, staff=False, *, role=None, actor=None):
    role = role or ("staff" if staff else "member")
    if role not in ROLES:
        raise ValueError("Unknown account type.")
    staff = role == "staff"
    if not re.fullmatch(r"[a-zA-Z0-9_-]{3,32}", name) or not 10 <= len(password) <= 128:
        raise ValueError(
            "Use 3–32 letters, numbers, underscores or hyphens and a 10–128 character password."
        )
    try:
        with db():
            new_id = (
                db()
                .execute(
                    "INSERT INTO users(name,password,staff) VALUES(?,?,?)",
                    (name, generate_password_hash(password), staff),
                )
                .lastrowid
            )
            db().execute(
                "INSERT INTO access_profiles(member,role) VALUES(?,?)", (new_id, role)
            )
            if actor:
                db().execute(
                    "INSERT INTO activity(actor,event) VALUES(?,?)",
                    (actor, f"Created {role} account {name}"),
                )
    except sqlite3.IntegrityError:
        raise ValueError("Username taken.") from None


@app.cli.command("create-staff")
@click.argument("name")
@click.password_option()
def staff_account(name, password):
    try:
        create_user(name, password, True)
    except ValueError as error:
        raise click.ClickException(str(error)) from error
    click.echo("Staff account created.")


from workspaces import ROLES, ACCESS, USER_QUERY, install_workspaces


@app.before_request
def identify():
    if any(
        isinstance(value, int) and value > 2**63 - 1
        for value in (request.view_args or {}).values()
    ):
        g.user = None
        abort(404)
    if request.endpoint == "static":
        return
    g.user = (
        db()
        .execute(
            USER_QUERY + " WHERE users.id=? AND COALESCE(p.disabled,0)=0",
            (session.get("uid"),),
        )
        .fetchone()
    )
    if g.user and g.user["version"] != session.get("version", 0):
        session.clear()
        g.user = None
    if request.method == "POST":
        token = request.form.get("csrf", "")
        if not token or not secrets.compare_digest(
            token.encode(), session.get("csrf", "").encode()
        ):
            abort(400)
    session.setdefault("csrf", secrets.token_hex(24))
    if g.user and g.user["role"] in ACCESS:
        if request.endpoint == "index":
            return redirect("/dashboard")
        shared = {
            "dashboard",
            "logout",
            "password_change",
            "workspace",
            "account",
            "health",
            "role_login",
            "ops_page", "ops_action", "ops_reports", "ops_export",
        }
        if request.endpoint not in shared | ACCESS[g.user["role"]]:
            abort(403)


def require(staff=False):
    if not g.user or (
        staff
        and not g.user["staff"]
        and request.endpoint not in ACCESS.get(g.user["role"], set())
    ):
        abort(403)


def back(message):
    flash(message)
    return redirect("/", code=303)


@app.post("/register")
def register():
    if g.user:
        return redirect("/dashboard", code=303)
    try:
        create_user(request.form["name"].strip(), request.form["password"])
    except ValueError as error:
        flash(str(error))
        return redirect("/register", code=303)
    flash("Account ready. Sign in to borrow equipment.")
    return redirect("/login", code=303)


@app.post("/login")
def login():
    user = (
        db()
        .execute(
            USER_QUERY.replace("users.id,", "users.password, users.id,", 1)
            + " WHERE users.name=? AND COALESCE(p.disabled,0)=0",
            (request.form["name"].strip(),),
        )
        .fetchone()
    )
    selected = request.form.get("selected", "")
    if selected and selected not in ROLES:
        abort(400)
    if (
        len(request.form["password"]) > 128
        or not user
        or not check_password_hash(user["password"], request.form["password"])
        or (selected and selected != user["role"])
    ):
        flash("Invalid username or password. Check the selected role.")
        return redirect("/login/" + selected if selected else "/login", code=303)
    session.clear()
    session["uid"] = user["id"]
    session["version"] = user["version"]
    return redirect(
        "/dashboard" if request.form.get("portal") == "1" else "/", code=303
    )


@app.post("/logout")
def logout():
    session.clear()
    return redirect("/", code=303)


def asset_fields(form):
    tag = form["tag"].strip().upper()
    title = form["title"].strip()
    category = form["category"].strip()
    if (
        not re.fullmatch("[A-Z0-9-]{1,24}", tag)
        or not 1 <= len(title) <= 80
        or not 1 <= len(category) <= 40
    ):
        raise ValueError(
            "Check the asset name, category and tag. Tags allow letters, digits and hyphens."
        )
    return tag, title, category


@app.post("/assets")
def add_asset():
    require(staff=True)
    try:
        with db():
            db().execute(
                "INSERT INTO assets(tag,title,category) VALUES(?,?,?)",
                asset_fields(request.form),
            )
    except ValueError as error:
        return back(str(error))
    except sqlite3.IntegrityError:
        return back("Tag already registered.")
    return back("Equipment added.")


def catalog():
    query = request.args.get("q", "").strip().casefold()
    sql = """
        SELECT a.*, (SELECT inspected FROM inspections WHERE asset=a.id ORDER BY id DESC LIMIT 1) AS last_seen, w.member AS watching, loc.room,loc.shelf, f.member AS saved, l.id AS loan, r.reason FROM assets a LEFT JOIN watches w ON w.asset=a.id AND w.member=? LEFT JOIN locations loc ON loc.asset=a.id LEFT JOIN favorites f ON f.asset=a.id AND f.member=? LEFT JOIN repairs r ON a.id=r.asset
        LEFT JOIN loans l ON a.id=l.asset AND l.returned IS NULL
        WHERE (instr(unicode_casefold(a.title),?) OR instr(unicode_casefold(a.tag),?))
    """
    args = [g.user["id"], g.user["id"], query, query]
    if request.args.get("watching") == "1":
        sql += " AND w.member IS NOT NULL"
    if request.args.get("saved") == "1":
        sql += " AND f.member IS NOT NULL"
    room = request.args.get("room", "").strip()
    if room:
        sql += " AND loc.room=? COLLATE NOCASE"
        args.append(room)
    category = request.args.get("category")
    if category:
        sql += " AND a.category=?"
        args.append(category)
    if request.args.get("free") == "1":
        sql += " AND l.id IS NULL AND r.asset IS NULL"
    if request.args.get("on_loan") == "1":
        sql += " AND l.id IS NOT NULL"
    if request.args.get("missing_location") == "1":
        sql += " AND (loc.room IS NULL OR trim(loc.room, ' ' || char(9) || char(10) || char(13))='')"
    sort = request.args.get("sort", "")
    order = {
        "title_desc": " ORDER BY a.title DESC,a.tag",
        "category_asc": " ORDER BY a.category ASC,a.title ASC,a.tag ASC",
    }.get(sort, " ORDER BY a.title,a.tag")
    return db().execute(sql + order, args).fetchall()


from datetime import date, timedelta


@app.post("/borrow/<int:asset>")
def borrow(asset):
    require()
    today = date.today()
    try:
        with db():
            db().execute(
                "INSERT INTO loans(asset,borrower,issued,due) VALUES(?,?,?,?)",
                (
                    asset,
                    g.user["id"],
                    today.isoformat(),
                    (today + timedelta(days=7)).isoformat(),
                ),
            )
    except sqlite3.IntegrityError as error:
        if str(error) == "overdue":
            return back("Return overdue equipment before borrowing again.")
        if str(error) == "Reserved for another member":
            return back("Equipment has an overlapping approved reservation.")
        if str(error) == "capacity":
            return back("Three loans already active. Return an item first.")
        return back("Equipment unavailable.")
    return back("Checked out for seven days.")


def active():
    loan_sort = request.args.get("loan_sort", "")
    order = {
        "due_desc": " ORDER BY l.due DESC,l.id ASC",
    }.get(loan_sort, " ORDER BY l.due ASC,l.id ASC")
    rows = (
        db()
        .execute(
            """
        SELECT l.*,(SELECT batch FROM kit_loans WHERE loan=l.id) AS batch,e.renewed,a.title,a.tag,u.name FROM loans l LEFT JOIN extensions e ON e.loan=l.id
        JOIN assets a ON a.id=l.asset JOIN users u ON u.id=l.borrower
        WHERE l.returned IS NULL AND (l.borrower=? OR ?=1)
    """ + order,
            (g.user["id"], g.user["staff"]),
        )
        .fetchall()
    )
    today = date.today()
    return [dict(row, status=due_status(row["due"], today)) for row in rows]


def receive(loan):
    with db():
        result = db().execute(
            "UPDATE loans SET returned=? WHERE id=? AND returned IS NULL",
            (date.today().isoformat(), loan),
        )
        return result.rowcount == 1


@app.post("/receive/<int:loan>")
def return_item(loan):
    require(staff=True)
    if not receive(loan):
        return back("No open loan found.")
    return back("Return recorded.")


@app.post("/repair/<int:asset>")
def repair(asset):
    require(staff=True)
    reason = request.form["reason"].strip()
    try:
        with db():
            db().execute("INSERT INTO repairs VALUES(?,?)", (asset, reason))
    except sqlite3.IntegrityError:
        return back("Cannot place hold. Check the reason and availability.")
    return back("Repair hold placed.")


@app.post("/restore/<int:asset>")
def restore(asset):
    require(staff=True)
    try:
        with db():
            count = db().execute("DELETE FROM repairs WHERE asset=?", (asset,)).rowcount
    except sqlite3.IntegrityError:
        return back("Complete preventive maintenance before clearing this hold.")
    return back("Hold cleared." if count else "No hold found.")


def due_status(due, today):
    days = (date.fromisoformat(due) - today).days
    if days < 0:
        return "Overdue"
    if days == 0:
        return "Due today"
    if days == 1:
        return "Due tomorrow"
    return "On schedule"


def completed(before, tag="", from_date=None, to_date=None):
    query = tag.strip().casefold()
    sql = """
        SELECT l.id,a.title,a.tag,u.name,l.issued,l.due,l.returned
        FROM loans l JOIN assets a ON a.id=l.asset JOIN users u ON u.id=l.borrower
        WHERE l.returned IS NOT NULL AND (l.borrower=? OR ?=1)
          AND (l.returned,l.id) < (?,?)
    """
    args = [g.user["id"], g.user["staff"], *before]
    if query:
        sql += " AND instr(unicode_casefold(a.tag),?)"
        args.append(query)
    if from_date:
        sql += " AND l.returned>=?"
        args.append(from_date)
    if to_date:
        sql += " AND l.returned<=?"
        args.append(to_date)
    return (
        db()
        .execute(sql + " ORDER BY l.returned DESC,l.id DESC LIMIT 21", args)
        .fetchall()
    )


def parse_history_date(value):
    text = value.strip()
    if not text:
        return None, False
    try:
        return date.fromisoformat(text).isoformat(), False
    except ValueError:
        return None, True


@app.get("/history")
def history():
    require()
    try:
        day = date.fromisoformat(request.args.get("day", "9999-12-31"))
        key = int(request.args.get("key", 2**63 - 1))
        if not 0 < key < 2**63:
            abort(400)
    except ValueError:
        abort(400)
    tag = request.args.get("tag", "").strip()
    from_date, bad_from = parse_history_date(request.args.get("from_date", ""))
    to_date, bad_to = parse_history_date(request.args.get("to_date", ""))
    date_error = (
        "Invalid date ignored. Enter dates in YYYY-MM-DD format."
        if bad_from or bad_to
        else None
    )
    rows = completed((day.isoformat(), key), tag, from_date, to_date)
    return render_template(
        "history.html",
        rows=rows[:20],
        more=len(rows) > 20,
        tag=tag,
        from_date=from_date or "",
        to_date=to_date or "",
        date_error=date_error,
    )


import csv
import io
from flask import Response


def spreadsheet_cell(value):
    text = str(value) if value is not None else ""
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(
        ("\t", "\r", "\n")
    ):
        return "'" + text
    return text


def register_csv(rows):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Tag", "Equipment", "Borrower", "Issued", "Due", "Returned"])
    for row in rows:
        writer.writerow([spreadsheet_cell(value) for value in row])
    return output.getvalue()


@app.get("/loans.csv")
def download():
    require(staff=True)
    rows = db().execute("""
        SELECT a.tag,a.title,u.name,l.issued,l.due,l.returned FROM loans l
        JOIN assets a ON a.id=l.asset JOIN users u ON u.id=l.borrower
        ORDER BY l.id DESC
    """)
    return Response(
        register_csv(rows),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=benchdesk-loans.csv"},
    )


@app.after_request
def private_pages(response):
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    )
    return response


@app.post("/favorites/<int:asset>")
def favorite(asset):
    require()
    action = request.form["action"]
    if action not in ("save", "remove"):
        abort(400)
    with db():
        if not db().execute("SELECT 1 FROM assets WHERE id=?", (asset,)).fetchone():
            abort(404)
        sql = (
            "INSERT OR IGNORE INTO favorites VALUES(?,?)"
            if action == "save"
            else "DELETE FROM favorites WHERE member=? AND asset=?"
        )
        db().execute(sql, (g.user["id"], asset))
    return back(
        "Equipment saved." if action == "save" else "Removed from saved equipment."
    )


@app.post("/renew/<int:loan>")
def renew(loan):
    require()
    day = date.today().isoformat()
    try:
        with db():
            result = db().execute(
                """
                INSERT INTO extensions(loan,original_due,renewed)
                SELECT id,due,? FROM loans WHERE id=? AND borrower=?
                AND returned IS NULL AND due>=?
                ON CONFLICT(loan) DO NOTHING
            """,
                (day, loan, g.user["id"], day),
            )
    except sqlite3.IntegrityError:
        return back("Renewal conflicts with an approved reservation.")
    return back(
        "Renewed for seven days." if result.rowcount else "Renewal unavailable."
    )


@app.post("/location/<int:asset>")
def location(asset):
    require(staff=True)
    room = request.form["room"].strip()
    shelf = request.form.get("shelf", "").strip()
    if not room or len(room) > 50 or len(shelf) > 30:
        return back("Check room and shelf lengths.")
    with db():
        result = db().execute(
            """
            INSERT INTO locations(asset,room,shelf) SELECT id,?,? FROM assets WHERE id=?
            ON CONFLICT(asset) DO UPDATE SET room=excluded.room,shelf=excluded.shelf
        """,
            (room, shelf, asset),
        )
        if not result.rowcount:
            abort(404)
    return back("Location updated.")


def repair_rows(tag, q="", from_date=None, to_date=None, limit=None):
    query = q.strip().casefold()
    sql = """
        SELECT h.*,a.tag,a.title FROM repair_log h JOIN assets a ON a.id=h.asset
        WHERE (?='' OR a.tag=? COLLATE NOCASE)
    """
    args = [tag, tag]
    if query:
        sql += " AND instr(unicode_casefold(h.note),?)"
        args.append(query)
    if from_date:
        sql += " AND date(h.opened)>=?"
        args.append(from_date)
    if to_date:
        sql += " AND date(h.opened)<=?"
        args.append(to_date)
    sql += " ORDER BY h.id DESC"
    if limit is not None:
        sql += " LIMIT ?"
        args.append(limit)
    return db().execute(sql, args)


def repair_filters():
    tag = request.args.get("tag", "").strip()
    q = request.args.get("q", "").strip()
    from_date, bad_from = parse_history_date(request.args.get("from_date", ""))
    to_date, bad_to = parse_history_date(request.args.get("to_date", ""))
    date_error = (
        "Invalid date ignored. Enter dates in YYYY-MM-DD format."
        if bad_from or bad_to
        else None
    )
    return tag, q, from_date, to_date, date_error


@app.get("/repairs")
def repairs():
    require(staff=True)
    tag, q, from_date, to_date, date_error = repair_filters()
    return render_template(
        "repairs.html",
        rows=repair_rows(tag, q, from_date, to_date, 100),
        tag=tag,
        q=q,
        from_date=from_date or "",
        to_date=to_date or "",
        date_error=date_error,
    )


@app.get("/repairs.csv")
def repairs_export():
    require(staff=True)
    tag, q, from_date, to_date, _ = repair_filters()
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        ["Tag", "Equipment", "Reason", "Status", "Opened UTC", "Closed UTC"]
    )
    for row in repair_rows(tag, q, from_date, to_date):
        status = "Closed" if row["closed"] else "In progress"
        writer.writerow(
            [
                spreadsheet_cell(value)
                for value in (
                    row["tag"],
                    row["title"],
                    row["note"],
                    status,
                    row["opened"],
                    row["closed"],
                )
            ]
        )
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=repairs.csv"},
    )


def inventory_summary():
    return db().execute("""
        SELECT a.category, COUNT(*) AS total,
          COUNT(l.id) AS borrowed, COUNT(r.asset) AS repairs,
          COUNT(*)-COUNT(l.id)-COUNT(r.asset) AS available
        FROM assets a LEFT JOIN loans l ON a.id=l.asset AND l.returned IS NULL
        LEFT JOIN repairs r ON r.asset=a.id
        GROUP BY a.category ORDER BY a.category
    """).fetchall()


def usage_since(start):
    return (
        db()
        .execute(
            """
        SELECT a.tag,a.title,COUNT(*) AS uses,COUNT(DISTINCT l.borrower) AS members
        FROM loans l JOIN assets a ON a.id=l.asset
        WHERE l.issued BETWEEN ? AND ?
        GROUP BY a.id ORDER BY uses DESC,a.tag LIMIT 10
    """,
            (start.isoformat(), date.today().isoformat()),
        )
        .fetchall()
    )


@app.get("/usage")
def usage():
    require(staff=True)
    days = request.args.get("days", 30, type=int)
    if days not in (7, 30, 90):
        abort(400)
    start = date.today() - timedelta(days=days - 1)
    return render_template(
        "usage.html",
        cases=case_totals(),
        recurring=repeated_faults(),
        stock=inventory_summary(),
        popular=usage_since(start),
        days=days,
    )


@app.get("/returns.ics")
def reminders():
    from reminders import calendar

    require()
    rows = db().execute(
        """
        SELECT l.id,l.due,a.title,a.tag FROM loans l JOIN assets a ON a.id=l.asset
        WHERE l.borrower=? AND l.returned IS NULL ORDER BY l.due,l.id
    """,
        (g.user["id"],),
    )
    return Response(
        calendar(rows),
        mimetype="text/calendar",
        headers={"Content-Disposition": "attachment; filename=returns.ics"},
    )


@app.post("/password")
def password_change():
    require()
    old = request.form["current"]
    new = request.form["new"]
    if not 10 <= len(new) <= 128 or new == old or new != request.form["confirm"]:
        return back("Use a different 10–128 character password and confirm it.")
    member = g.user["id"]
    stored = (
        db().execute("SELECT password FROM users WHERE id=?", (member,)).fetchone()[0]
    )
    if not check_password_hash(stored, old):
        return back("Current password incorrect.")
    with db():
        result = db().execute(
            "UPDATE users SET password=? WHERE id=? AND password=?",
            (generate_password_hash(new), member, stored),
        )
        if not result.rowcount:
            abort(409)
        db().execute(
            """
            INSERT INTO session_versions(member,version) VALUES(?,1)
            ON CONFLICT(member) DO UPDATE SET version=version+1
        """,
            (member,),
        )
    session.clear()
    return back("Password changed. Sign in again.")


@app.cli.command("backup")
@click.argument("destination", type=click.Path(dir_okay=False, path_type=Path))
def backup(destination):
    """Save a verified copy. Keep it private because it contains member data."""
    from snapshots import snapshot

    try:
        snapshot(app.config["DATABASE"], destination)
    except FileExistsError as error:
        raise click.ClickException(
            "Choose a new file. Destination already exists."
        ) from error
    except (ValueError, sqlite3.Error, OSError) as error:
        raise click.ClickException(str(error)) from error
    click.echo("Verified backup saved.")


@app.cli.command("check-db")
def check_database():
    """Apply pending migrations and check the desk database."""
    from snapshots import verify

    try:
        connection = db()
        probe = connection.cursor()
        probe.row_factory = None
        verify(probe)
    except (ValueError, sqlite3.Error, RuntimeError) as error:
        raise click.ClickException(str(error)) from error
    click.echo("Desk database verified.")


@app.post("/issues/<int:asset>")
def report_issue(asset):
    require()
    text = request.form["description"].strip()
    if not 5 <= len(text) <= 600:
        return back("Describe the problem in 5–600 characters.")
    with db():
        result = db().execute(
            """
            INSERT INTO issues(asset,reporter,description)
            SELECT id,?,? FROM assets WHERE id=? ON CONFLICT DO NOTHING
        """,
            (g.user["id"], text, asset),
        )
    return back(
        "Report submitted."
        if result.rowcount
        else "Check the asset or your existing report."
    )


@app.get("/issues")
def issues():
    require()
    scope = request.args.get("scope", "all")
    restrictions = {
        "closed": "i.closed IS NOT NULL",
        "all": "1",
        "mine": "i.owner=:member",
        "open": "i.closed IS NULL",
        "unclaimed": "i.owner IS NULL AND i.closed IS NULL",
    }
    if scope not in restrictions or (
        scope in ("mine", "unclaimed") and not g.user["staff"]
    ):
        abort(400)
    q = request.args.get("q", "").strip()
    sql = """
        SELECT i.*,o.name AS handler,
        EXISTS(SELECT 1 FROM repairs WHERE asset=i.asset) AS held,
        EXISTS(SELECT 1 FROM loans WHERE asset=i.asset AND returned IS NULL) AS borrowed,a.title,a.tag,u.name AS author FROM issues i
        JOIN assets a ON a.id=i.asset JOIN users u ON u.id=i.reporter
        LEFT JOIN users o ON o.id=i.owner
        WHERE (i.reporter=:member OR :staff=1) AND """ + restrictions[scope]
    params = {"member": g.user["id"], "staff": g.user["staff"]}
    if q:
        sql += " AND instr(unicode_casefold(i.description), :query)"
        params["query"] = q.casefold()
    orders = {
        "oldest": " ORDER BY i.id ASC",
    }
    sort = request.args.get("sort", "")
    sort = sort if sort in orders else ""
    order = orders.get(sort, " ORDER BY i.id DESC")
    rows = db().execute(sql + order, params)
    return render_template("issues.html", rows=rows, q=q, scope=scope, sort=sort)


def issue_notice(text):
    flash(text)
    return redirect("/work/tech" if g.user["role"] == "tech" else "/issues", code=303)


@app.post("/issues/<int:number>/assignment")
def assignment(number):
    require(staff=True)
    action = request.form["action"]
    if action not in ("claim", "release"):
        abort(400)
    member = g.user["id"]
    target, current = (member, None) if action == "claim" else (None, member)
    with db():
        result = db().execute(
            """
            UPDATE issues SET owner=? WHERE id=? AND owner IS ? AND closed IS NULL
        """,
            (target, number, current),
        )
    return issue_notice(
        "Assignment updated." if result.rowcount else "Assignment unavailable."
    )


@app.post("/issues/<int:number>/close")
def close_issue(number):
    require(staff=True)
    note = request.form["resolution"].strip()
    if not 5 <= len(note) <= 500:
        return issue_notice("Write a resolution of 5–500 characters.")
    with db():
        result = db().execute(
            """
            UPDATE issues SET resolution=?,closed=CURRENT_TIMESTAMP
            WHERE id=? AND owner=? AND closed IS NULL
        """,
            (note, number, g.user["id"]),
        )
    return issue_notice(
        "Report closed." if result.rowcount else "Claim an open report first."
    )


@app.post("/issues/<int:number>/hold")
def issue_hold(number):
    require(staff=True)
    reason = request.form["reason"].strip()
    if not 1 <= len(reason) <= 100:
        return issue_notice("Enter a staff note of up to 100 characters.")
    try:
        with db():
            result = db().execute(
                """
                INSERT INTO repairs(asset,reason)
                SELECT asset,? FROM issues WHERE id=? AND owner=? AND closed IS NULL
            """,
                (f"Case {number}: {reason}", number, g.user["id"]),
            )
    except sqlite3.IntegrityError:
        return issue_notice("Check for a current loan or repair.")
    return issue_notice(
        "Repair hold placed." if result.rowcount else "Claim an open report first."
    )


def case_totals():
    return db().execute("""
        SELECT COUNT(*) FILTER (WHERE closed IS NULL AND owner IS NULL) AS waiting,
               COUNT(*) FILTER (WHERE closed IS NULL AND owner IS NOT NULL) AS reviewing,
               COUNT(closed) AS finished,
               COUNT(*) FILTER (WHERE closed IS NULL AND created<=datetime('now','-48 hours')) AS stale
        FROM issues
    """).fetchone()


def repeated_faults():
    return db().execute("""
        SELECT a.tag,a.title,COUNT(*) AS reports, COUNT(DISTINCT reporter) AS reporters
        FROM issues i JOIN assets a ON a.id=i.asset
        WHERE i.created>=datetime('now','-30 days')
        GROUP BY a.id HAVING COUNT(*)>=2
        ORDER BY reports DESC,a.tag LIMIT 10
    """).fetchall()


@app.post("/watch/<int:asset>")
def watch(asset):
    require()
    action = request.form["action"]
    member = g.user["id"]
    with db():
        if action == "stop":
            db().execute(
                "DELETE FROM watches WHERE member=? AND asset=?", (member, asset)
            )
            return back("Watch removed.")
        if action != "start":
            abort(400)
        result = db().execute(
            """
            INSERT OR IGNORE INTO watches(member,asset)
            SELECT ?,a.id FROM assets a WHERE a.id=? AND
            (EXISTS(SELECT 1 FROM loans WHERE asset=a.id AND returned IS NULL)
             OR EXISTS(SELECT 1 FROM repairs WHERE asset=a.id))
        """,
            (member, asset),
        )
    return back(
        "Watching equipment."
        if result.rowcount
        else "Already watched or currently available."
    )


def ready_watches(member):
    return (
        db()
        .execute(
            """
        SELECT a.id,a.title,a.tag FROM watches w
        JOIN assets a ON a.id=w.asset
        WHERE w.member=? AND NOT EXISTS (
            SELECT 1 FROM loans WHERE asset=w.asset AND returned IS NULL
        ) AND NOT EXISTS (SELECT 1 FROM repairs WHERE asset=w.asset)
        ORDER BY w.started,a.tag
    """,
            (member,),
        )
        .fetchall()
    )


@app.post("/watch/clear-ready")
def clear_ready():
    require()
    tags = request.form.getlist("shown")
    if not 1 <= len(tags) <= 3 or any(
        not re.fullmatch("[0-9]{1,18}", tag) for tag in tags
    ):
        abort(400)
    with db():
        db().executemany(
            """
            DELETE FROM watches WHERE member=? AND asset=?
            AND NOT EXISTS(SELECT 1 FROM loans WHERE asset=watches.asset AND returned IS NULL)
            AND NOT EXISTS(SELECT 1 FROM repairs WHERE asset=watches.asset)
        """,
            [(g.user["id"], tag) for tag in tags],
        )
    return back("Available watches updated.")


@app.post("/inspect/<int:asset>")
def inspect_asset(asset):
    require(staff=True)
    observed = request.form["room"].strip()
    if not 1 <= len(observed) <= 50:
        return back("Enter the room where you found this item.")
    with db():
        result = db().execute(
            """
            INSERT INTO inspections(asset,inspector,expected,observed)
            SELECT a.id,?,loc.room,? FROM assets a
            LEFT JOIN locations loc ON loc.asset=a.id
            WHERE a.id=? AND NOT EXISTS(
                SELECT 1 FROM loans WHERE asset=a.id AND returned IS NULL
            )
        """,
            (g.user["id"], observed, asset),
        )
    return back(
        "Inspection recorded." if result.rowcount else "Check the tag and loan status."
    )


INSPECTION_OUTCOMES = (
    "Matched",
    "Mismatch",
    "On loan",
    "Unassigned at check",
    "Unchecked",
)


def inspection_rows(q="", outcome=""):
    query = q.strip().casefold()
    base = """
        SELECT a.tag,a.title,i.expected,i.observed,i.inspected,u.name,
          CASE WHEN l.id IS NOT NULL THEN 'On loan'
               WHEN i.id IS NULL THEN 'Unchecked'
               WHEN i.expected IS NULL THEN 'Unassigned at check'
               WHEN i.expected=i.observed COLLATE NOCASE THEN 'Matched'
               ELSE 'Mismatch' END AS outcome
        FROM assets a
        LEFT JOIN inspections i ON i.id=(
            SELECT id FROM inspections WHERE asset=a.id ORDER BY id DESC LIMIT 1
        )
        LEFT JOIN users u ON i.inspector=u.id
        LEFT JOIN loans l ON l.asset=a.id AND l.returned IS NULL
    """
    where = []
    args = []
    if query:
        where.append(
            "(instr(unicode_casefold(tag),?) OR instr(unicode_casefold(title),?))"
        )
        args.extend((query, query))
    if outcome in INSPECTION_OUTCOMES:
        where.append("outcome=?")
        args.append(outcome)
    sql = f"SELECT * FROM ({base})"
    if where:
        sql += " WHERE " + " AND ".join(where)
    return db().execute(sql + " ORDER BY tag", args)


@app.get("/inspections")
def inspections():
    require(staff=True)
    flagged = request.args.get("flagged") == "1"
    q = request.args.get("q", "").strip()
    outcome = request.args.get("outcome", "")
    outcome = outcome if outcome in INSPECTION_OUTCOMES else ""
    rows = [
        r
        for r in inspection_rows(q, outcome)
        if not flagged or r["outcome"] not in ("Matched", "On loan")
    ]
    return render_template(
        "inspections.html",
        rows=rows,
        flagged=flagged,
        q=q,
        outcome=outcome,
        outcomes=INSPECTION_OUTCOMES,
    )


@app.get("/inspections.csv")
def inspection_export():
    require(staff=True)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        [
            "Tag",
            "Equipment",
            "Expected",
            "Observed",
            "Inspected UTC",
            "Inspector",
            "Outcome",
        ]
    )
    for row in inspection_rows():
        writer.writerow([spreadsheet_cell(value) for value in row])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=inspections.csv"},
    )


@app.cli.command("verify-backup")
@click.argument("source", type=click.Path(exists=True, dir_okay=False, path_type=Path))
def verify_backup(source):
    """Check a backup in read-only mode without applying migrations."""
    from snapshots import verify_file

    try:
        version = verify_file(source)
    except (sqlite3.Error, OSError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    click.echo(f"Backup verified. Schema version {version}.")


from kits import install as install_kits

install_kits(app, db, require, spreadsheet_cell)


from portal import install as install_portal

install_portal(app, db, active, inventory_summary, case_totals, ready_watches)

install_workspaces(
    app, db, create_user, asset_fields, inspection_rows, spreadsheet_cell
)


from operations.web import install_operations

install_operations(app, db, spreadsheet_cell)

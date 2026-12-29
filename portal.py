"""Public pages, role-scoped dashboards and optional starter inventory."""

import click
from flask import abort, g, redirect, render_template, request


def install(app, db, active, inventory_summary, case_totals, ready_watches):
    @app.get("/login")
    @app.get("/register")
    def account():
        if g.user:
            return redirect("/dashboard")
        return render_template("account.html", signup=request.path == "/register")

    @app.get("/dashboard")
    def dashboard():
        if not g.user:
            return redirect("/login")
        if g.user["role"] not in ("member", "staff"):
            return redirect("/work/" + g.user["role"])
        return redirect("/staff" if g.user["staff"] else "/member")

    @app.get("/member")
    @app.get("/staff")
    @app.get("/inventory")
    def overview():
        if not g.user:
            return redirect("/login")
        view = request.path[1:]
        if view != "member" and not g.user["staff"]:
            abort(403)
        uid = g.user["id"]
        loans = active()
        if view == "member":
            loans = [loan for loan in loans if loan["borrower"] == uid]
        overdue = sum(item["status"] == "Overdue" for item in loans)
        stock = inventory_summary()
        totals = {
            key: sum(row[key] for row in stock)
            for key in ("total", "available", "borrowed", "repairs")
        }
        if view == "member":
            saved = (
                db()
                .execute("SELECT COUNT(*) FROM favorites WHERE member=?", (uid,))
                .fetchone()[0]
            )
            metrics = [
                ("My loans", len(loans), "/#loans"),
                ("Overdue", overdue, "/?overdue_only=1#loans"),
                ("Saved", saved, "/?saved=1#catalog"),
                ("Ready now", len(ready_watches(uid)), "/?watching=1&free=1#catalog"),
            ]
        elif view == "staff":
            cases = case_totals()
            metrics = [
                ("Active loans", len(loans), "/#loans"),
                ("Overdue", overdue, "/?overdue_only=1#loans"),
                (
                    "Due today",
                    sum(l["status"] == "Due today" for l in loans),
                    "/?due_today=1#loans",
                ),
                ("Unclaimed reports", cases["waiting"], "/issues?scope=unclaimed"),
            ]
        else:
            metrics = [
                ("Equipment", totals["total"], "/#catalog"),
                ("Available", totals["available"], "/?free=1#catalog"),
                ("On loan", totals["borrowed"], "/?on_loan=1#catalog"),
                ("Under repair", totals["repairs"], "/repairs"),
            ]
        return render_template(
            "overview.html", view=view, metrics=metrics, loans=loans, stock=stock
        )

    @app.cli.command("sample-inventory")
    def sample_inventory():
        """Add optional example equipment without overwriting existing tags."""
        samples = [
            ("CAM-01", "Mirrorless camera", "Photography", "Studio A", "A1"),
            ("MIC-01", "USB studio microphone", "Audio", "Studio A", "A2"),
            ("TRI-01", "Travel tripod", "Photography", "Studio A", "B1"),
            ("LED-01", "LED light panel", "Lighting", "Studio B", "C2"),
            ("ARD-01", "Arduino starter set", "Electronics", "Lab 2", "D1"),
            ("SCP-01", "Digital oscilloscope", "Electronics", "Lab 2", "D2"),
            ("REC-01", "Field recorder", "Audio", "Studio B", "C3"),
            ("LUX-01", "Light meter", "Lighting", "Studio B", "C4"),
        ]
        count = 0
        with db() as conn:
            for tag, title, category, room, shelf in samples:
                item = conn.execute(
                    "INSERT OR IGNORE INTO assets(tag,title,category) VALUES(?,?,?)",
                    (tag, title, category),
                )
                if item.rowcount:
                    conn.execute(
                        "INSERT INTO locations(asset,room,shelf) VALUES(?,?,?)",
                        (item.lastrowid, room, shelf),
                    )
                    count += 1
        click.echo(f"Added {count} items.")

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(409)
    @app.errorhandler(413)
    def problem(error):
        reasons = {
            400: "This form is missing information or has expired. Reload the page and try again.",
            409: "This record has changed. Refresh the dashboard and try again.",
            403: "This account does not have access to that page.",
            404: "We couldn't find this page or record.",
            413: "This submission is too large.",
        }
        return (
            render_template(
                "problem.html", code=error.code, reason=reasons[error.code]
            ),
            error.code,
        )

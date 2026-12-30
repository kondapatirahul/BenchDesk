"""Flask adapters; domain logic stays independent of HTTP and templates."""
import sqlite3
from flask import Response, abort, flash, g, redirect, render_template, request, url_for
from . import reservations, maintenance, transfers, stocktake, supplies, training
from .common import AccessDenied, OperationError
from .analytics import report_list, execute_report, report_csv, ReportError

VIEWS = {
    "reservations": ("Reservations", ("member","staff"), reservations.rows),
    "maintenance": ("Preventive maintenance", ("stock","tech","audit","admin"), maintenance.rows),
    "transfers": ("Equipment transfers", ("stock","admin","audit"), transfers.rows),
    "stocktake": ("Room stocktake", ("stock","audit","admin"), stocktake.rows),
    "supplies": ("Consumable inventory", ("member","staff","stock","audit","admin"), supplies.rows),
    "training": ("Safety induction", ("member","staff","audit","admin"), training.rows),
}
ACTIONS = {
 "reservation-request":("reservations", reservations.request_reservation),
 "reservation-review":("reservations", reservations.review),
 "reservation-cancel":("reservations", reservations.cancel),
 "reservation-fulfill":("reservations", reservations.fulfill),
 "maintenance-schedule":("maintenance", maintenance.schedule),
 "maintenance-begin":("maintenance", maintenance.begin),
 "maintenance-complete":("maintenance", maintenance.complete),
 "maintenance-cancel":("maintenance", maintenance.cancel),
 "transfer-propose":("transfers", transfers.propose),
 "transfer-review":("transfers", transfers.review),
 "transfer-execute":("transfers", transfers.execute_transfer),
 "transfer-cancel":("transfers", transfers.cancel),
 "stocktake-open":("stocktake", stocktake.open_count),
 "stocktake-observe":("stocktake", stocktake.observe),
 "stocktake-submit":("stocktake", stocktake.submit),
 "stocktake-close":("stocktake", stocktake.close),
 "supply-register":("supplies", supplies.add_item),
 "supply-receive":("supplies", supplies.receive),
 "supply-request":("supplies", supplies.request_supply),
 "supply-decide":("supplies", supplies.decide),
 "supply-cancel":("supplies", supplies.cancel),
 "training-request":("training", training.request_training),
 "training-assess":("training", training.assess),
 "training-cancel":("training", training.cancel),
}

def install_operations(app, db, spreadsheet_cell):
    def actor():
        if not g.user:
            abort(403)
        return dict(g.user)

    @app.get("/operations")
    def ops_page():
        who=actor()
        permitted={key:value for key,value in VIEWS.items() if who["role"] in value[1]}
        selected=request.args.get("view",next(iter(permitted),""))
        if selected not in permitted:
            abort(403)
        title,_,load=permitted[selected]
        conn=db()
        data={"rows":load(conn,who)}
        if selected in ("reservations","maintenance","transfers"):
            data["assets"]=conn.execute("SELECT id,tag,title FROM assets ORDER BY tag").fetchall()
        if selected=="stocktake":
            data["items"]=stocktake.items(conn,who)
            data["rooms"]=conn.execute("SELECT DISTINCT room FROM locations ORDER BY room").fetchall()
        if selected=="supplies":
            data["items"]=supplies.items(conn,who)
        if selected=="training":
            data["categories"]=conn.execute("SELECT DISTINCT category FROM assets ORDER BY category").fetchall()
        return render_template("operations.html", views=permitted, selected=selected, title=title,
            role=who["role"], **data)

    @app.post("/operations/action/<action>")
    def ops_action(action):
        who=actor()
        if action not in ACTIONS:
            abort(404)
        view,fn=ACTIONS[action]
        try:
            fn(db(),who,request.form)
        except AccessDenied:
            abort(403)
        except OperationError as error:
            flash(str(error))
        except sqlite3.IntegrityError:
            flash("The record changed or no longer meets its database constraints. Refresh and try again.")
        else:
            flash("Operation recorded.")
        return redirect(url_for("ops_page",view=view),code=303)

    @app.get("/operations/reports")
    def ops_reports():
        who=actor()
        available=report_list(who["role"])
        selected=request.args.get("report",available[0].key if available else "")
        result=None
        error=None
        try:
            result=execute_report(db(),who,selected,request.args)
        except AccessDenied:
            abort(403)
        except ReportError as exc:
            error=str(exc)
        return render_template("operations_reports.html", available=available, selected=selected,
            result=result,error=error)

    @app.get("/operations/reports.csv")
    def ops_export():
        who=actor()
        try:
            result=execute_report(db(),who,request.args.get("report",""),request.args)
        except AccessDenied:
            abort(403)
        except ReportError:
            abort(400)
        return Response(report_csv(result,spreadsheet_cell),mimetype="text/csv",
            headers={"Content-Disposition":"attachment; filename=benchdesk-"+result["key"]+".csv"})

"""Role-scoped aggregate report engine with explicit sources and safe export."""
from dataclasses import dataclass
from datetime import date, datetime
from collections import defaultdict
from statistics import mean, median
import csv
import io
import math
from .common import AccessDenied

class ReportError(ValueError):
    pass

@dataclass(frozen=True)
class Source:
    roles: tuple
    sql: str
    member_column: str = ""

SOURCES = {
    "assets": Source(("staff","stock","tech","audit","admin"), """SELECT a.id,a.category,loc.room,loc.shelf,
        CASE WHEN l.id IS NOT NULL THEN 'On loan' WHEN r.asset IS NOT NULL THEN 'Under repair' ELSE 'Available' END AS status
        FROM assets a LEFT JOIN locations loc ON loc.asset=a.id LEFT JOIN repairs r ON r.asset=a.id
        LEFT JOIN loans l ON l.asset=a.id AND l.returned IS NULL"""),
    "loans": Source(("member","staff","audit","admin"), """SELECT l.id,a.category,loc.room,l.borrower,l.issued,l.due,l.returned,
        CASE WHEN l.returned IS NULL THEN 'Open' ELSE 'Returned' END AS status,
        CASE WHEN e.loan IS NULL THEN 0 ELSE 1 END AS renewed,
        CASE WHEN kl.loan IS NULL THEN 0 ELSE 1 END AS kit
        FROM loans l JOIN assets a ON a.id=l.asset LEFT JOIN locations loc ON loc.asset=a.id
        LEFT JOIN extensions e ON e.loan=l.id LEFT JOIN kit_loans kl ON kl.loan=l.id""","borrower"),
    "issues": Source(("member","staff","tech","audit","admin"), """SELECT i.id,a.category,loc.room,i.reporter,i.owner,i.created,i.closed,
        CASE WHEN i.closed IS NOT NULL THEN 'Closed' WHEN i.owner IS NOT NULL THEN 'Assigned' ELSE 'Unclaimed' END AS status
        FROM issues i JOIN assets a ON a.id=i.asset LEFT JOIN locations loc ON loc.asset=a.id""","reporter"),
    "inspections": Source(("stock","audit","admin"), """SELECT i.id,a.category,i.expected AS room,i.observed,i.inspected,
        CASE WHEN i.expected IS NULL THEN 'No location' WHEN i.expected=i.observed THEN 'Matched' ELSE 'Mismatch' END AS status
        FROM inspections i JOIN assets a ON a.id=i.asset"""),
    "procurement": Source(("stock","admin","audit"), """SELECT p.id,p.category,p.status,p.created,
        CASE WHEN p.asset IS NULL THEN 0 ELSE 1 END AS received FROM procurement p"""),
    "findings": Source(("audit","admin"), """SELECT f.id,a.category,loc.room,f.created,
        CASE WHEN f.outcome IS NULL THEN 'Open' ELSE 'Resolved' END AS status
        FROM findings f JOIN assets a ON a.id=f.asset LEFT JOIN locations loc ON loc.asset=a.id"""),
    "reservations": Source(("member","staff"), """SELECT r.id,r.member,a.category,loc.room,r.starts,r.ends,r.status,r.created
        FROM desk_reservations r JOIN assets a ON a.id=r.asset LEFT JOIN locations loc ON loc.asset=a.id""","member"),
    "maintenance": Source(("stock","tech","audit","admin"), """SELECT m.id,a.category,loc.room,m.priority,m.due_on,m.status,m.created,m.completed
        FROM desk_maintenance m JOIN assets a ON a.id=m.asset LEFT JOIN locations loc ON loc.asset=a.id"""),
    "transfers": Source(("stock","audit","admin"), """SELECT t.id,a.category,t.old_room,t.new_room,t.status,t.created,t.completed
        FROM desk_transfers t JOIN assets a ON a.id=t.asset"""),
    "stocktakes": Source(("stock","audit","admin"), """SELECT s.id,s.room,s.status,s.created,s.closed,COUNT(i.id) AS items,
        SUM(CASE WHEN i.observed='Uncounted' THEN 1 ELSE 0 END) AS remaining,
        SUM(CASE WHEN i.observed IN ('Missing','Moved') THEN 1 ELSE 0 END) AS discrepancies
        FROM desk_stocktakes s LEFT JOIN desk_stocktake_items i ON i.stocktake=s.id GROUP BY s.id"""),
    "supplies": Source(("staff","stock","audit","admin"), """SELECT id,unit,available,reorder_at,created,
        CASE WHEN available<=reorder_at THEN 'Low stock' ELSE 'Above reorder point' END AS status FROM desk_consumables"""),
    "supply_requests": Source(("member","staff","stock","audit","admin"), """SELECT r.id,r.member,c.unit,r.quantity,r.status,r.created,r.issued
        FROM desk_supply_requests r JOIN desk_consumables c ON c.id=r.item""","member"),
    "training": Source(("member","staff","audit","admin"), """SELECT id,member,category,status,expires,created,completed FROM desk_training""","member"),
    "movement": Source(("stock","audit","admin"), """SELECT m.id,c.unit,m.delta,m.created,
        CASE WHEN m.delta>0 THEN 'Receipt' ELSE 'Issue' END AS status FROM desk_supply_movements m
        JOIN desk_consumables c ON c.id=m.item""")
}

def load_rows(conn, actor, source):
    info=SOURCES[source]
    if actor["role"] not in info.roles:
        raise AccessDenied("This report is not available.")
    query=info.sql
    args=()
    if actor["role"]=="member":
        query="SELECT * FROM ("+query+") WHERE "+info.member_column+"=?"
        args=(actor["id"],)
    # Technician cases are already limited to own or unclaimed open reports in the workspace.
    if actor["role"]=="tech" and source=="issues":
        query="SELECT * FROM ("+query+") WHERE status<>'Closed' AND (owner IS NULL OR owner=?)"
        args=(actor["id"],)
    return [dict(row) for row in conn.execute(query,args)]

def label(value):
    return str(value).strip() if value is not None and str(value).strip() else "Not recorded"

def parse_date(value):
    if not isinstance(value,str) or len(value)<10:
        return None
    try:
        prefix=value[:10]
        parsed=date.fromisoformat(prefix)
        if parsed.isoformat()!=prefix:
            return None
        if len(value)>10:
            datetime.fromisoformat(value.replace("Z","+00:00"))
        return parsed
    except ValueError:
        return None

def days(start,end):
    a=parse_date(start)
    b=parse_date(end)
    return (b-a).days if a and b else None

def month(value):
    parsed=parse_date(value)
    return parsed.strftime("%Y-%m") if parsed else "Date unavailable"

def age_band(value,reference):
    age=days(value,reference)
    if age is None or age<0:
        return "Date unavailable"
    if age==0:
        return "Today"
    if age<=7:
        return "1–7 days"
    if age<=30:
        return "8–30 days"
    return "31+ days"

def schedule_band(value,reference):
    distance=days(reference,value)
    if distance is None:
        return "Date unavailable"
    if distance<0:
        return "Past date"
    if distance==0:
        return "Today"
    if distance<=7:
        return "Next 7 days"
    if distance<=30:
        return "Next 8–30 days"
    return "Later"

def duration(start,end):
    value=days(start,end)
    return value if value is not None and value>=0 else None

def measure(key,title,kind,fn):
    return Metric(key,title,kind,fn)

@dataclass(frozen=True)
class Metric:
    key: str
    title: str
    kind: str
    value: object

@dataclass(frozen=True)
class Report:
    key: str
    title: str
    description: str
    source: str
    roles: tuple
    dimension: str
    group: object
    metrics: tuple
    date_field: str = ""
    include: object = None

def validate(report):
    if report.source not in SOURCES or not set(report.roles)<=set(SOURCES[report.source].roles):
        raise RuntimeError("Invalid report visibility")
    if len({metric.key for metric in report.metrics})!=len(report.metrics):
        raise RuntimeError("Duplicate metric key")
    if not report.metrics or report.metrics[0].key!="records":
        raise RuntimeError("Report must start with record count")
    return report

def filters(options=None):
    options=options or {}
    reference=options.get("as_of") or date.today().isoformat()
    start=options.get("start","")
    end=options.get("end","")
    for value in (reference,start,end):
        if value and (not parse_date(value) or len(value)!=10):
            raise ReportError("Choose valid calendar dates.")
    if start and end and start>end:
        raise ReportError("Start date must be before or equal to end date.")
    return {"as_of":reference,"start":start,"end":end,
        "status":str(options.get("status","ALL"))[:50] or "ALL",
        "query":str(options.get("query","")).strip().casefold()[:100],
        "sort":str(options.get("sort","records"))[:40],
        "direction":"asc" if options.get("direction")=="asc" else "desc"}

def calculate(rows,metric,context):
    values=[metric.value(row,context) for row in rows]
    if metric.kind=="count":
        return sum(bool(value) for value in values)
    if metric.kind=="rate":
        return round(100*sum(bool(value) for value in values)/len(values),2) if values else None
    valid=[value for value in values if isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)]
    if metric.kind=="sum":
        return round(sum(valid),2)
    if not valid:
        return None
    if metric.kind=="mean":
        return round(mean(valid),2)
    if metric.kind=="median":
        return round(median(valid),2)
    raise RuntimeError("Unknown metric")

def calculate_report(report, rows, actor, options=None):
    validate(report)
    if actor["role"] not in report.roles:
        raise AccessDenied("Report not available for this role.")
    settings=filters(options)
    groups=defaultdict(list)
    selected=[]
    statuses=sorted({label(row.get("status")) for row in rows})
    for row in rows:
        if report.include is not None and not report.include(row,settings):
            continue
        if settings["status"]!="ALL" and label(row.get("status"))!=settings["status"]:
            continue
        if report.date_field and (settings["start"] or settings["end"]):
            parsed=parse_date(row.get(report.date_field))
            if parsed is None:
                continue
            key=parsed.isoformat()
            if settings["start"] and key<settings["start"] or settings["end"] and key>settings["end"]:
                continue
        group=label(report.group(row,settings))
        if settings["query"] and settings["query"] not in group.casefold():
            continue
        groups[group].append(row)
        selected.append(row)
    result_rows=[]
    for group,items in groups.items():
        line={"group":group}
        line.update({metric.key:calculate(items,metric,settings) for metric in report.metrics})
        result_rows.append(line)
    columns=[("group",report.dimension)]+[(metric.key,metric.title) for metric in report.metrics]
    column_keys={key for key,_ in columns}
    sort=settings["sort"] if settings["sort"] in column_keys else "records"
    sorted_rows=sorted(result_rows,key=lambda row:row["group"].casefold())
    defined=[row for row in sorted_rows if row[sort] is not None]
    missing=[row for row in sorted_rows if row[sort] is None]
    defined.sort(key=lambda row:row[sort].casefold() if isinstance(row[sort],str) else row[sort],
        reverse=settings["direction"]=="desc")
    totals={"group":"All matching records"}
    totals.update({metric.key:calculate(selected,metric,settings) for metric in report.metrics})
    # Quantities of different physical units must not be added together.
    if report.source in ("supplies","supply_requests","movement") and len({row.get("unit") for row in selected}) > 1:
        for metric in report.metrics:
            if metric.kind == "sum":
                totals[metric.key] = None
    chart=sorted(result_rows,key=lambda row:row["records"],reverse=True)[:12]
    maximum=max([1]+[row["records"] for row in chart])
    bars=[{"label":row["group"],"value":row["records"],"width":round(row["records"]/maximum*100,2)} for row in chart]
    return {"key":report.key,"title":report.title,"description":report.description,
        "columns":columns,"rows":defined+missing,"totals":totals,"bars":bars,
        "visible":len(rows),"matched":len(selected),"filters":settings,"status_options":statuses,
        "date_field":report.date_field}

def report_list(role):
    from .reports.catalog import CATALOG
    return [report for report in CATALOG if role in report.roles]

def execute_report(conn,actor,key,options=None):
    from .reports.catalog import CATALOG
    report=next((item for item in CATALOG if item.key==key),None)
    if report is None:
        raise ReportError("Select a report from the library.")
    if actor["role"] not in report.roles:
        raise AccessDenied("Report not available for this role.")
    return calculate_report(report,load_rows(conn,actor,report.source),actor,options)

def report_csv(result,cell):
    buffer=io.StringIO(newline="")
    writer=csv.writer(buffer)
    columns=result["columns"]
    writer.writerow([cell(title) for _,title in columns])
    for row in [*result["rows"],result["totals"]]:
        writer.writerow([cell(row[key]) if row[key] is not None else "" for key,_ in columns])
    return buffer.getvalue()

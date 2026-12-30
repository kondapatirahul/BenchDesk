"""End-to-end domain behavior on the real SQLite schema."""
import sqlite3
import unittest
from datetime import date, timedelta
from pathlib import Path
from operations import reservations, maintenance, transfers, stocktake, supplies, training
from operations.analytics import execute_report, load_rows, report_list, report_csv
from operations.common import AccessDenied, OperationError
from snapshots import verify

SCHEMA = Path(__file__).resolve().parents[1] / "schema.sql"

class OperationsTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory=sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA.read_text())
        self.conn.execute("PRAGMA user_version=9")
        names=("member","staff","stock","tech","audit","admin","other")
        self.actors={}
        for number,role in enumerate(names,1):
            actual_role=role if role!="other" else "member"
            self.conn.execute("INSERT INTO users(id,name,password,staff) VALUES(?,?,?,?)",
                              (number,role,"not-a-real-login",actual_role=="staff"))
            self.conn.execute("INSERT INTO access_profiles(member,role) VALUES(?,?)",(number,actual_role))
            self.actors[role]={"id":number,"role":actual_role}
        self.conn.executemany("INSERT INTO assets(id,tag,title,category) VALUES(?,?,?,?)",[
            (1,"CAM-1","Camera","Photography"),(2,"MIC-1","Microphone","Audio"),(3,"CAM-2","Camera","Photography")])
        self.conn.executemany("INSERT INTO locations(asset,room,shelf) VALUES(?,?,?)",[
            (1,"Lab A","1"),(2,"Lab A","2"),(3,"Lab B","3")])
        self.conn.commit()
        self.today=date.today().isoformat()
        self.tomorrow=(date.today()+timedelta(days=1)).isoformat()
        self.next_week=(date.today()+timedelta(days=7)).isoformat()

    def tearDown(self):
        self.conn.close()

    def get(self,table,id):
        return self.conn.execute(f"SELECT * FROM {table} WHERE id=?",(id,)).fetchone()

    def book(self,actor="member",asset=1,start=None,end=None):
        return reservations.request_reservation(self.conn,self.actors[actor],
            {"asset":asset,"starts":start or self.today,"ends":end or self.next_week,"purpose":"Camera training session"})

    def approve(self,number):
        return reservations.review(self.conn,self.actors["staff"],{"id":number,"decision":"Approved","note":"Approved by desk"})

    def loan(self,asset,actor):
        self.conn.execute("INSERT INTO loans(asset,borrower,issued,due) VALUES(?,?,?,?)",
                          (asset,self.actors[actor]["id"],self.today,self.next_week))
        self.conn.commit()

    def test_reservation_approval_checks_overlap_and_checkout(self):
        first=self.book()
        second=self.book(actor="other")
        self.approve(first)
        with self.assertRaises(OperationError):
            self.approve(second)
        self.assertEqual(self.get("desk_reservations",second)["status"],"Requested")
        with self.assertRaises(sqlite3.IntegrityError):
            self.loan(1,"other")
        self.conn.rollback()
        self.loan(1,"member")
        reservations.fulfill(self.conn,self.actors["staff"],{"id":first})
        self.assertEqual(self.get("desk_reservations",first)["status"],"Fulfilled")

    def test_reservation_cancellation_is_ownership_scoped(self):
        first=self.book()
        with self.assertRaises(AccessDenied):
            reservations.cancel(self.conn,self.actors["other"],{"id":first})
        reservations.cancel(self.conn,self.actors["member"],{"id":first})
        self.assertEqual(self.get("desk_reservations",first)["status"],"Cancelled")
        self.assertEqual(reservations.rows(self.conn,self.actors["other"]),[])

    def test_reservation_date_cap_and_duplicate(self):
        first=self.book()
        self.assertGreater(first,0)
        with self.assertRaises(OperationError):
            self.book()
        with self.assertRaises(OperationError):
            self.book(asset=2,start=self.next_week,end=self.today)
        with self.assertRaises(OperationError):
            self.book(asset=2,start=(date.today()-timedelta(days=1)).isoformat())

    def test_reservation_approval_blocks_existing_active_checkout(self):
        self.loan(1,"other")
        number=self.book()
        with self.assertRaises(OperationError):
            self.approve(number)

    def test_approved_reservation_restricts_renewal(self):
        self.loan(1,"other")
        start=(date.today()+timedelta(days=9)).isoformat()
        end=(date.today()+timedelta(days=13)).isoformat()
        number=self.book(start=start,end=end)
        self.approve(number)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO extensions(loan,original_due,renewed) VALUES(?,?,?)",(1,self.next_week,self.today))
        self.conn.rollback()
        self.assertEqual(self.get("loans",1)["due"],self.next_week)

    def planned(self,asset=1):
        return maintenance.schedule(self.conn,self.actors["stock"],
            {"asset":asset,"due_on":self.today,"task":"Inspect power connections","priority":"High"})

    def test_maintenance_creates_and_protects_hold(self):
        number=self.planned()
        maintenance.begin(self.conn,self.actors["tech"],{"id":number})
        self.assertEqual(self.get("desk_maintenance",number)["status"],"In progress")
        self.assertEqual(self.conn.execute("SELECT reason FROM repairs WHERE asset=1").fetchone()[0],
                         f"Preventive maintenance #{number}")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM repairs WHERE asset=1")
        self.conn.rollback()
        with self.assertRaises(sqlite3.IntegrityError):
            self.loan(1,"member")
        self.conn.rollback()
        maintenance.complete(self.conn,self.actors["tech"],{"id":number,"result":"Electrical inspection passed"})
        self.assertEqual(self.get("desk_maintenance",number)["status"],"Completed")
        self.assertIsNone(self.conn.execute("SELECT 1 FROM repairs WHERE asset=1").fetchone())

    def test_maintenance_rejects_loan_and_duplicate_schedule(self):
        number=self.planned()
        with self.assertRaises(OperationError):
            self.planned()
        self.loan(1,"member")
        with self.assertRaises(OperationError):
            maintenance.begin(self.conn,self.actors["tech"],{"id":number})
        self.assertEqual(self.get("desk_maintenance",number)["status"],"Scheduled")

    def test_maintenance_cancel_before_start_only(self):
        number=self.planned()
        maintenance.cancel(self.conn,self.actors["stock"],{"id":number})
        with self.assertRaises(OperationError):
            maintenance.begin(self.conn,self.actors["tech"],{"id":number})

    def propose(self,asset=1):
        return transfers.propose(self.conn,self.actors["stock"],
            {"asset":asset,"room":"Lab B","shelf":"5","reason":"Consolidate camera inventory"})

    def test_transfer_requires_approval_and_updates_location(self):
        number=self.propose()
        with self.assertRaises(OperationError):
            transfers.execute_transfer(self.conn,self.actors["stock"],{"id":number})
        with self.assertRaises(AccessDenied):
            transfers.review(self.conn,self.actors["stock"],{"id":number,"decision":"Approved"})
        transfers.review(self.conn,self.actors["admin"],{"id":number,"decision":"Approved"})
        transfers.execute_transfer(self.conn,self.actors["stock"],{"id":number})
        row=self.conn.execute("SELECT room,shelf FROM locations WHERE asset=1").fetchone()
        self.assertEqual(tuple(row),("Lab B","5"))
        self.assertEqual(self.get("desk_transfers",number)["status"],"Completed")

    def test_transfer_rejects_stale_location(self):
        number=self.propose()
        transfers.review(self.conn,self.actors["admin"],{"id":number,"decision":"Approved"})
        self.conn.execute("UPDATE locations SET room='Lab C' WHERE asset=1")
        self.conn.commit()
        with self.assertRaises(OperationError):
            transfers.execute_transfer(self.conn,self.actors["stock"],{"id":number})
        self.assertEqual(self.get("desk_transfers",number)["status"],"Approved")

    def test_transfer_rejects_active_loan(self):
        number=self.propose()
        transfers.review(self.conn,self.actors["admin"],{"id":number,"decision":"Approved"})
        self.loan(1,"member")
        with self.assertRaises(OperationError):
            transfers.execute_transfer(self.conn,self.actors["stock"],{"id":number})

    def test_stocktake_full_workflow_and_frozen_membership(self):
        number=stocktake.open_count(self.conn,self.actors["stock"],{"room":"Lab A"})
        items=stocktake.items(self.conn,self.actors["stock"])
        self.assertEqual(len(items),2)
        # Moving another asset into the room does not rewrite count membership.
        self.conn.execute("UPDATE locations SET room='Lab A' WHERE asset=3")
        self.conn.commit()
        with self.assertRaises(OperationError):
            stocktake.submit(self.conn,self.actors["stock"],{"id":number})
        stocktake.observe(self.conn,self.actors["stock"],{"id":items[0]["id"],"observed":"Present","note":""})
        with self.assertRaises(OperationError):
            stocktake.observe(self.conn,self.actors["stock"],{"id":items[1]["id"],"observed":"Missing","note":""})
        stocktake.observe(self.conn,self.actors["stock"],{"id":items[1]["id"],"observed":"Missing","note":"Not found on shelf"})
        stocktake.submit(self.conn,self.actors["stock"],{"id":number})
        stocktake.close(self.conn,self.actors["audit"],{"id":number})
        self.assertEqual(self.get("desk_stocktakes",number)["status"],"Closed")
        self.assertEqual(stocktake.rows(self.conn,self.actors["audit"])[0]["discrepancies"],1)
        self.assertEqual(len(stocktake.items(self.conn,self.actors["stock"])),2)

    def test_stocktake_respects_current_loan_state(self):
        stocktake.open_count(self.conn,self.actors["stock"],{"room":"Lab A"})
        item=stocktake.items(self.conn,self.actors["stock"])[0]
        self.loan(1,"member")
        with self.assertRaises(OperationError):
            stocktake.observe(self.conn,self.actors["stock"],{"id":item["id"],"observed":"Present","note":""})
        stocktake.observe(self.conn,self.actors["stock"],{"id":item["id"],"observed":"On loan","note":""})
        self.assertEqual(self.get("desk_stocktake_items",item["id"])["observed"],"On loan")

    def supply(self):
        return supplies.add_item(self.conn,self.actors["stock"],{"sku":"CABLE-TIE","title":"Cable ties","unit":"piece","reorder_at":5})

    def test_supply_issue_records_balanced_ledger(self):
        item=self.supply()
        supplies.receive(self.conn,self.actors["stock"],{"id":item,"quantity":10,"reason":"Supplier delivery"})
        request=supplies.request_supply(self.conn,self.actors["member"],{"item":item,"quantity":4,"purpose":"Organize studio cables"})
        supplies.decide(self.conn,self.actors["staff"],{"id":request,"decision":"Issued"})
        self.assertEqual(self.get("desk_consumables",item)["available"],6)
        self.assertEqual(self.conn.execute("SELECT SUM(delta) FROM desk_supply_movements").fetchone()[0],6)
        with self.assertRaises(OperationError):
            supplies.decide(self.conn,self.actors["staff"],{"id":request,"decision":"Issued"})
        self.assertEqual(self.get("desk_consumables",item)["available"],6)

    def test_insufficient_supply_does_not_change_status(self):
        item=self.supply()
        req=supplies.request_supply(self.conn,self.actors["member"],{"item":item,"quantity":1,"purpose":"Organize studio cables"})
        with self.assertRaises(OperationError):
            supplies.decide(self.conn,self.actors["staff"],{"id":req,"decision":"Issued"})
        self.assertEqual(self.get("desk_supply_requests",req)["status"],"Requested")
        self.assertEqual(self.get("desk_consumables",item)["available"],0)

    def test_training_expiry_and_role_access(self):
        number=training.request_training(self.conn,self.actors["member"],{"category":"Audio","note":"Learn studio equipment"})
        with self.assertRaises(AccessDenied):
            training.assess(self.conn,self.actors["member"],{"id":number,"decision":"Completed","result":"passed","expires":self.next_week})
        with self.assertRaises(OperationError):
            training.assess(self.conn,self.actors["staff"],{"id":number,"decision":"Completed","result":"Passed induction","expires":"2000-01-01"})
        training.assess(self.conn,self.actors["staff"],{"id":number,"decision":"Completed","result":"Passed induction","expires":self.next_week})
        self.assertEqual(self.get("desk_training",number)["status"],"Completed")
        self.assertEqual(training.rows(self.conn,self.actors["other"]),[])

    def test_report_queries_and_security(self):
        self.book()
        self.book(actor="other",asset=2)
        visible=load_rows(self.conn,self.actors["member"],"reservations")
        self.assertEqual(len(visible),1)
        with self.assertRaises(AccessDenied):
            load_rows(self.conn,self.actors["member"],"assets")
        for actor in self.actors.values():
            for report in report_list(actor["role"]):
                result=execute_report(self.conn,actor,report.key,{"as_of":self.today})
                self.assertEqual(result["totals"]["records"],result["matched"])
                self.assertTrue(result["columns"])

    def test_backup_schema_includes_new_tables(self):
        # verify expects tuple rows rather than sqlite3.Row.
        self.conn.row_factory=None
        verify(self.conn)
        self.conn.execute("DROP TABLE desk_training")
        with self.assertRaises(ValueError):
            verify(self.conn)

    def test_quantity_totals_are_not_mixed_across_units(self):
        item=self.supply()
        supplies.receive(self.conn,self.actors["stock"],{"id":item,"quantity":10,"reason":"Supplier delivery"})
        other=supplies.add_item(self.conn,self.actors["stock"],{"sku":"TAPE","title":"Tape","unit":"roll","reorder_at":1})
        supplies.receive(self.conn,self.actors["stock"],{"id":other,"quantity":3,"reason":"Supplier delivery"})
        result=execute_report(self.conn,self.actors["stock"],"supply_unit",{"as_of":self.today})
        self.assertIsNone(result["totals"]["available"])
        quantities={row["group"]:row["available"] for row in result["rows"]}
        self.assertEqual(quantities,{"piece":10,"roll":3})

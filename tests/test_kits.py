import tempfile
import unittest
from pathlib import Path
from app import app, db


class Kits(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        previous = app.config["DATABASE"]
        self.addCleanup(app.config.update, DATABASE=previous)
        app.config.update(TESTING=True, DATABASE=Path(folder.name) / "kits.db")
        self.client = app.test_client()
        with app.app_context(), db():
            db().executemany(
                "INSERT INTO users(name,password,staff) VALUES(?,'disabled',?)",
                [("staff", 1), ("member", 0), ("other", 0)],
            )
            db().executemany(
                "INSERT INTO assets(tag,title,category) VALUES(?,?,'Media')",
                [
                    ("CAM", "Camera"),
                    ("MIC", "Microphone"),
                    ("ST", "Stand"),
                    ("SD", "Card"),
                ],
            )
        self.login(1)

    def login(self, member):
        with self.client.session_transaction() as state:
            state.clear()
            state["uid"] = member
            state["csrf"] = "test-token"

    def post(self, path, **fields):
        return self.client.post(
            path, data=dict(csrf="test-token", **fields), follow_redirects=True
        )

    def create(self):
        return self.post("/kits", name="Studio", tags="cam, MIC")

    def scalar(self, sql):
        with app.app_context():
            return db().execute(sql).fetchone()[0]

    def test_creation(self):
        self.assertIn("Microphone", self.create().text)
        self.assertIn("in use", self.create().text)
        self.assertEqual(2, self.scalar("SELECT COUNT(*) FROM kit_items"))

    def test_invalid_parts(self):
        for tags in ["CAM", "cam,CAM", "CAM,missing", "CAM,MIC,ST,SD", "CAM,"]:
            self.post("/kits", name="Bad", tags=tags)
        self.assertEqual(0, self.scalar("SELECT count(*) FROM kits"))
        self.login(2)
        self.assertEqual(403, self.create().status_code)

    def test_stale_edit(self):
        self.create()
        data = dict(name="Interview", tags="MIC,ST", revision="1")
        self.assertIn("Kit updated", self.post("/kits/1/edit", **data).text)
        self.assertIn("Kit changed", self.post("/kits/1/edit", **data).text)
        self.assertEqual(2, self.scalar("SELECT revision FROM kits"))

    def test_edit_rollback(self):
        self.create()
        self.post("/kits/1/edit", name="Broken", tags="MIC,XYZ", revision="1")
        self.assertEqual("Studio", self.scalar("SELECT name FROM kits"))
        self.assertEqual(2, self.scalar("SELECT COUNT(*) FROM kit_items"))

    def test_component_search(self):
        self.create()
        self.assertIn("Camera", self.client.get("/kits?q=mic").text)
        self.assertIn("No kits", self.client.get("/kits?q=%25").text)

    def test_unicode_casefold_search(self):
        self.post("/kits", name="Stra\u00dfe Kit", tags="CAM,MIC")
        self.assertIn("Stra\u00dfe Kit", self.client.get("/kits?q=STRASSE").text)
        self.assertIn("Stra\u00dfe Kit", self.client.get("/kits?q=STRASSE%20KIT").text)

    def test_ready_filter(self):
        self.create()
        self.post("/repair/1", reason="Lens")
        self.assertIn("No kits", self.client.get("/kits?ready=1").text)
        self.assertIn("Under repair", self.client.get("/kits").text)
        self.post("/restore/1")
        self.post("/borrow/2")
        self.assertIn("No kits", self.client.get("/kits?ready=1").text)

    def borrow(self):
        self.create()
        self.login(2)
        return self.post("/kits/1/borrow", revision="1")

    def test_checkout(self):
        self.assertIn("Kit checked out", self.borrow().text)
        self.assertEqual(2, self.scalar("SELECT COUNT(*) FROM kit_loans"))
        self.assertIn("unavailable", self.post("/kits/1/borrow", revision="1").text)
        self.assertEqual(1, self.scalar("SELECT COUNT(*) FROM kit_batches"))

    def test_second_item_failure(self):
        self.create()
        self.post("/repair/2", reason="Cable")
        self.login(2)
        self.post("/kits/1/borrow", revision="1")
        self.assertEqual(0, self.scalar("SELECT COUNT(*) FROM loans"))
        self.assertEqual(0, self.scalar("SELECT COUNT(*) FROM kit_batches"))

    def test_partial_capacity(self):
        self.create()
        self.login(2)
        self.post("/borrow/3")
        self.post("/borrow/4")
        self.assertIn("slots", self.post("/kits/1/borrow", revision="1").text)
        self.assertEqual(2, self.scalar("SELECT COUNT(*) FROM loans"))

    def test_receipt_cursor_validation(self):
        for cursor in [
            "abc",
            "-1",
            "??",
            "9223372036854775808",
            "12345678901234567890",
        ]:
            with self.subTest(cursor=cursor):
                response = self.client.get(
                    f"/kits/receipts?before={cursor}"
                )
                self.assertEqual(400, response.status_code)

        response = self.client.get(
            "/kits/receipts?before=9223372036854775807"
        )
        self.assertEqual(200, response.status_code)

    def test_private_receipt(self):
        self.borrow()
        self.login(3)
        self.assertEqual(404, self.client.get("/kits/receipts/1").status_code)
        self.assertIn("No kit receipts", self.client.get("/kits/receipts").text)
        self.login(1)
        self.assertIn("0/2 returned", self.client.get("/kits/receipts").text)

    def test_original_contents(self):
        self.borrow()
        self.login(1)
        self.post("/kits/1/edit", name="Changed", tags="MIC,ST", revision="1")
        page = self.client.get("/kits/receipts/1").text
        self.assertIn("Studio", page)
        self.assertIn("Camera", page)
        self.assertNotIn("Stand", page)

    def test_partial_return(self):
        self.borrow()
        self.login(1)
        self.post("/receive/1")
        self.post("/borrow/1")
        result = self.post("/kits/receipts/1/return", tags="mic")
        self.assertIn("Fully returned", result.text)
        self.assertEqual(
            1, self.scalar("SELECT count(*) FROM loans WHERE returned IS NULL")
        )

    def test_tag_validation(self):
        self.borrow()
        url = "/kits/receipts/1/return"
        self.assertEqual(403, self.post(url, tags="CAM,MIC").status_code)
        self.login(1)
        for tags in ["CAM", "CAM,ST", "CAM,MIC,MIC"]:
            self.assertIn("exactly once", self.post(url, tags=tags).text)
        self.assertEqual(0, self.scalar("SELECT count(returned) FROM loans"))
        self.assertIn("Kit received", self.post(url, tags="MIC,CAM").text)

    def test_joint_renewal(self):
        self.borrow()
        url = "/kits/receipts/1/renew"
        self.assertIn("Kit extended", self.post(url).text)
        self.assertIn("cannot be renewed", self.post(url).text)
        self.assertEqual(2, self.scalar("SELECT COUNT(*) FROM extensions"))
        self.assertEqual(
            2,
            self.scalar(
                "SELECT count(*) FROM extensions e JOIN loans l ON e.loan=l.id WHERE date(e.original_due,'+7 days')=l.due"
            ),
        )

    def test_mixed_renewal(self):
        self.borrow()
        self.post("/renew/1")
        self.assertIn("cannot be renewed", self.post("/kits/receipts/1/renew").text)
        self.assertEqual(1, self.scalar("SELECT COUNT(*) FROM extensions"))
        self.login(1)
        self.assertEqual(403, self.post("/kits/receipts/1/renew").status_code)

    def test_archive_with_loans(self):
        self.borrow()
        self.assertEqual(403, self.client.get("/kits/archive").status_code)
        self.login(1)
        self.post("/kits/1/status", action="archive", revision="1")
        self.assertIn("Studio", self.client.get("/kits/archive").text)
        self.login(2)
        self.assertIn("No kits", self.client.get("/kits").text)
        self.assertIn("Studio", self.client.get("/kits/receipts/1").text)
        self.assertEqual(
            2, self.scalar("SELECT count(*) FROM loans WHERE returned IS NULL")
        )

    def test_status_action_validation_and_missing_kit(self):
        self.create()

        response = self.post(
            "/kits/1/status", action="delete", revision="1"
        )
        self.assertEqual(400, response.status_code)

        self.login(2)
        response = self.post(
            "/kits/1/status", action="archive", revision="1"
        )
        self.assertEqual(403, response.status_code)

        self.login(1)
        response = self.post(
            "/kits/999/status", action="archive", revision="1"
        )
        self.assertIn("Kit changed", response.text)
        self.assertEqual(0, self.scalar("SELECT archived FROM kits WHERE id=1"))

    def test_archive_list_empty_state(self):
        self.create()
        page = self.client.get("/kits/archive")
        self.assertEqual(200, page.status_code)
        self.assertIn("No archived kits.", page.text)
        self.assertNotIn("Studio", page.text)

    def test_archived_list_order_and_piece_counts(self):
        self.create()
        self.post("/kits", name="Field", tags="ST,SD")

        self.post("/kits/1/status", action="archive", revision="1")
        self.post("/kits/2/status", action="archive", revision="1")

        page = self.client.get("/kits/archive")
        self.assertEqual(200, page.status_code)
        self.assertLess(page.text.index("Field"), page.text.index("Studio"))
        self.assertEqual(2, page.text.count("2 pieces"))

    def test_restore_revision(self):
        self.create()
        self.post("/kits/1/status", action="archive", revision="1")
        self.assertIn("Kit changed", self.post("/kits/1/borrow", revision="2").text)
        self.post("/kits/1/status", action="restore", revision="2")
        self.assertIn("Kit changed", self.post("/kits/1/borrow", revision="1").text)
        self.assertIn("Kit checked out", self.post("/kits/1/borrow", revision="3").text)

    def test_usage(self):
        self.borrow()
        self.login(1)
        self.post("/receive/1")
        page = self.client.get("/kits/usage").text
        self.assertIn("Checkouts · 1", page)
        self.assertIn("Outstanding pieces · 1 of 2", page)
        self.assertIn(
            "Studio,Active,1,1,2,1,1", self.client.get("/kits/usage.csv").text
        )

    def test_usage_protection(self):
        self.post("/kits", name="=Demo", tags="CAM,MIC")
        self.assertIn(
            "'=Demo,Active,0,0,0,0,0", self.client.get("/kits/usage.csv").text
        )
        self.login(2)
        for url in ["/kits/usage", "/kits/usage.csv"]:
            self.assertEqual(403, self.client.get(url).status_code)

    def test_audit_kit(self):
        self.create()
        runner = app.test_cli_runner()
        self.assertEqual(0, runner.invoke(args=["check-db"]).exit_code)
        with app.app_context(), db():
            db().execute("DELETE FROM kit_items WHERE asset=1")
        self.assertIn(
            "Invalid component count", runner.invoke(args=["check-db"]).output
        )

    def test_audit_receipt(self):
        self.borrow()
        runner = app.test_cli_runner()
        self.assertEqual(0, runner.invoke(args=["check-db"]).exit_code)
        with app.app_context(), db():
            db().execute("UPDATE kit_batches SET member=3")
        dest = app.config["DATABASE"].with_name("suspect.db")
        result = runner.invoke(args=["backup", str(dest)])
        self.assertIn("Inconsistent kit receipt", result.output)
        self.assertFalse(dest.exists())

    def test_archive_revision_validation(self):
        self.create()

        for version in ["", "-1", "1.5", "１２", "1234567890123"]:
            response = self.post(
                "/kits/1/status",
                action="archive",
                revision=version,
            )
            self.assertEqual(400, response.status_code)

        self.assertEqual(
            0, self.scalar("SELECT archived FROM kits WHERE id=1")
        )
        self.assertEqual(
            1, self.scalar("SELECT revision FROM kits WHERE id=1")
        )

import tempfile
import unittest
from pathlib import Path
from app import app, db, create_user
from workspaces import ROLES


class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        f = tempfile.TemporaryDirectory()
        cls.addClassCleanup(f.cleanup)
        cls.addClassCleanup(
            app.config.update, DATABASE=app.config["DATABASE"], TESTING=app.testing
        )
        app.config.update(TESTING=True, DATABASE=Path(f.name) / "seed.db")
        with app.app_context():
            for role in ROLES:
                create_user(role, "example-pass", role=role)
        cls.seed = app.config["DATABASE"]

    def setUp(self):
        file = self.seed.with_name("test.db")
        file.write_bytes(self.seed.read_bytes())
        app.config["DATABASE"] = file
        self.client = app.test_client()

    def use(self, role):
        with self.client.session_transaction() as s:
            s.clear()
            s.update(uid=list(ROLES).index(role) + 1, csrf="token")

    def post(self, path, **data):
        return self.client.post(
            path, data=dict(csrf="token", **data), follow_redirects=True
        )

    def test_logins(self):
        for role in ROLES:
            self.use(role)
            self.post("/logout")
            self.assertEqual(200, self.client.get("/login/" + role).status_code)
            with self.client.session_transaction() as state:
                token = state["csrf"]
            result = self.client.post(
                "/login",
                data=dict(
                    name=role,
                    password="example-pass",
                    selected=role,
                    portal="1",
                    csrf=token,
                ),
                follow_redirects=True,
            )
            self.assertEqual(result.status_code, 200)
            self.assertEqual(
                result.request.path,
                "/" + role if role in ("member", "staff") else "/work/" + role,
            )

    def test_wrong_role(self):
        self.client.get("/login/admin")
        with self.client.session_transaction() as state:
            state["csrf"] = "token"
        self.assertIn(
            "Invalid username",
            self.post(
                "/login", selected="admin", name="member", password="example-pass"
            ).text,
        )
        self.assertEqual(403, self.client.get("/work/admin").status_code)
    def test_each_role_can_open_own_workspace(self):
        for role in ("stock", "tech", "audit", "admin"):
            with self.subTest(role=role):
                self.use(role)
                response = self.client.get(f"/work/{role}")
                self.assertEqual(200, response.status_code)
    def test_unknown_workspace_roles_return_not_found(self):
        self.use("admin")

        self.assertEqual(404, self.client.get("/login/unknown").status_code)
        self.assertEqual(404, self.client.get("/work/unknown").status_code)

    def test_authenticated_role_login_redirects_to_dashboard(self):
        self.use("stock")

        response = self.client.get("/login/admin")

        self.assertEqual(302, response.status_code)
        self.assertEqual("/dashboard", response.location)
        
    def test_boundaries(self):
        for role in ROLES:
            self.use(role)
            for other in ["tech", "stock", "audit", "admin"]:
                if role != other:
                    self.assertEqual(403, self.client.get("/work/" + other).status_code)
            if role != "admin":
                self.assertEqual(403, self.post("/accounts").status_code)
            if role != "staff":
                self.assertEqual(403, self.post("/receive/1").status_code)
            if role not in ("staff", "stock"):
                self.assertEqual(403, self.post("/assets").status_code)
            if role != "audit":
                self.assertEqual(403, self.client.get("/audit.csv").status_code)

    def test_order(self):
        self.use("stock")
        self.assertIn(
            "Pending",
            self.post(
                "/purchases", item="Lens", category="Media", justification="Class"
            ).text,
        )
        self.assertEqual(409, self.post("/purchases/1/receive", tag="C1").status_code)
        self.assertEqual(
            403, self.post("/purchases/1/decision", status="Approved").status_code
        )
        self.use("admin")
        self.post("/purchases/1/decision", status="Approved")
        self.use("stock")
        self.assertIn("C1", self.post("/purchases/1/receive", tag="C1").text)
        self.assertEqual(409, self.post("/purchases/1/receive", tag="C2").status_code)
    def test_purchase_receive_rejects_invalid_and_duplicate_tags(self):
        self.use("stock")
        self.post(
            "/purchases",
            item="Projector",
            category="Media",
            justification="Classroom use",
        )

        self.use("admin")
        self.post("/purchases/1/decision", status="Approved")

        self.use("stock")
        self.post("/assets", tag="EXISTING", title="Camera", category="Media")

        invalid = self.post("/purchases/1/receive", tag=" ")
        self.assertIn("tag", invalid.text.lower())

        duplicate = self.post("/purchases/1/receive", tag="EXISTING")
        self.assertIn("Tag already in use", duplicate.text)

        with app.app_context():
            order = db().execute(
                "SELECT status, asset FROM procurement WHERE id=1"
            ).fetchone()
            self.assertEqual("Approved", order["status"])
            self.assertIsNone(order["asset"])
    def test_purchase_decision_rejects_invalid_and_repeat_decisions(self):
        self.use("stock")
        self.post(
            "/purchases",
            item="Projector",
            category="Media",
            justification="Classroom use",
        )

        self.use("admin")
        self.assertEqual(
            400,
            self.post("/purchases/1/decision", status="Pending").status_code,
        )

        self.assertIn(
            "Approved",
            self.post("/purchases/1/decision", status="Approved").text,
        )

        self.assertEqual(
            409,
            self.post("/purchases/1/decision", status="Declined").status_code,
        )

        self.assertEqual(
            409,
            self.post("/purchases/99/decision", status="Approved").status_code,
        )
    def test_purchase_request_rejects_invalid_fields(self):
        self.use("stock")

        invalid_requests = [
            {"item": " ", "category": "Media", "justification": "Class"},
            {"item": "Lens", "category": "C" * 41, "justification": "Class"},
            {"item": "Lens", "category": "Media", "justification": "J" * 251},
        ]

        for values in invalid_requests:
            response = self.post("/purchases", **values)
            self.assertEqual(400, response.status_code)

        with app.app_context():
            count = db().execute(
                "SELECT COUNT(*) FROM procurement"
            ).fetchone()[0]
            self.assertEqual(0, count)
    def test_inspections(self):
        self.use("stock")
        self.post("/assets", tag="C1", title="Camera", category="Media")
        self.post("/location/1", room="Lab A")
        self.post("/inspect/1", room="Lab B")
        self.use("audit")
        self.assertIn("Mismatch", self.client.get("/audit.csv").text)
        self.assertIn(
            "Pending review", self.post("/findings", tag="C1", note="Wrong shelf").text
        )
        self.use("admin")
        self.assertIn(
            "Resolved", self.post("/findings/1/resolve", outcome="Moved").text
        )
        self.use("audit")
        self.assertIn("Moved", self.client.get("/work/audit").text)
    def test_finding_resolution_rejects_invalid_and_repeat_updates(self):
        self.use("stock")
        self.post("/assets", tag="C1", title="Camera", category="Media")

        self.use("audit")
        self.post("/findings", tag="C1", note="Wrong shelf")

        self.use("admin")
        self.assertEqual(
            400,
            self.post("/findings/1/resolve", outcome=" ").status_code,
        )
        self.assertEqual(
            400,
            self.post("/findings/1/resolve", outcome="X" * 301).status_code,
        )

        self.assertIn(
            "Resolution recorded",
            self.post("/findings/1/resolve", outcome="Moved").text,
        )
        self.assertEqual(
            409,
            self.post("/findings/1/resolve", outcome="Lost").status_code,
        )
        self.assertEqual(
            409,
            self.post("/findings/99/resolve", outcome="Moved").status_code,
        )
    def test_audit_export_escapes_formula_cells(self):
        self.use("stock")
        self.post(
            "/assets",
            tag="C1",
            title="=HYPERLINK(\"https://example.com\")",
            category="Media",
        )
        self.post("/location/1", room="Lab A")
        self.post("/inspect/1", room="Lab B")

        self.use("audit")
        response = self.client.get("/audit.csv")

        self.assertEqual(200, response.status_code)
        self.assertIn("text/csv", response.content_type)
        self.assertIn(
            "'=HYPERLINK",
            response.get_data(as_text=True),
        )   
    def test_findings_rejects_invalid_and_duplicate_entries(self):
        self.use("stock")
        self.post("/assets", tag="C1", title="Camera", category="Media")

        self.use("audit")
        self.assertEqual(
            400,
            self.post("/findings", tag="C1", note=" " * 5).status_code,
        )

        self.assertIn(
            "Finding sent",
            self.post("/findings", tag="C1", note="Wrong shelf").text,
        )

        self.assertIn(
            "Check the tag",
            self.post("/findings", tag="C1", note="Another issue").text,
        )

        self.assertIn(
            "Check the tag",
            self.post("/findings", tag="UNKNOWN", note="Missing asset").text,
        )
    def test_technician(self):
        self.use("stock")
        self.post("/assets", tag="C1", title="Camera", category="Media")
        self.use("member")
        self.post("/issues/1", description="broken switch")
        self.use("tech")
        self.assertIn(
            "Resolve case", self.post("/issues/1/assignment", action="claim").text
        )
        self.assertIn(
            "Clear repair hold", self.post("/issues/1/hold", reason="Testing").text
        )
        self.post("/restore/1")
        self.post("/issues/1/close", resolution="Replaced switch")
        self.use("member")
        self.assertIn("Replaced switch", self.client.get("/issues").text)

    def test_suspend(self):
        self.use("admin")
        self.assertIn(
            "Account created",
            self.post(
                "/accounts", role="tech", name="newtech", password="new-password"
            ).text,
        )
        self.post("/accounts/1/status", disabled="1")
        self.use("member")
        self.assertEqual(302, self.client.get("/member").status_code)
        self.use("admin")
        self.post("/accounts/1/status", disabled="0")
        self.use("member")
        self.assertEqual(302, self.client.get("/member").status_code)
    def test_account_creation_rejects_invalid_details(self):
        self.use("admin")

        invalid_accounts = [
            {"name": "ab", "password": "valid-password", "role": "member"},
            {"name": "validuser", "password": "short", "role": "member"},
            {"name": "bad name", "password": "valid-password", "role": "member"},
            {"name": "newuser", "password": "valid-password", "role": "unknown"},
        ]

        for details in invalid_accounts:
            response = self.post("/accounts", **details)
            self.assertIn("Use 3", response.text) if details["role"] != "unknown" else self.assertIn(
                "Unknown account type", response.text
            )

        duplicate = self.post(
            "/accounts",
            name="member",
            password="valid-password",
            role="member",
        )
        self.assertIn("Username taken", duplicate.text)
    def test_account_creation_saves_role_and_activity(self):
        self.use("admin")

        response = self.post(
            "/accounts",
            name="newstaff",
            password="valid-password",
            role="staff",
        )
        self.assertIn("Account created", response.text)

        with app.app_context():
            user = db().execute(
                """SELECT users.id, users.name, access_profiles.role
                   FROM users
                   JOIN access_profiles ON access_profiles.member=users.id
                   WHERE users.name=?""",
                ("newstaff",),
            ).fetchone()

            self.assertIsNotNone(user)
            self.assertEqual("staff", user["role"])

            activity = db().execute(
                "SELECT actor, event FROM activity ORDER BY id DESC LIMIT 1"
            ).fetchone()

            self.assertEqual(list(ROLES).index("admin") + 1, activity["actor"])
            self.assertIn("Created staff account newstaff", activity["event"])
    def test_account_status_rejects_invalid_updates(self):
        self.use("admin")
        admin_id = list(ROLES).index("admin") + 1

        self.assertEqual(
            400,
            self.post(f"/accounts/{admin_id}/status", disabled="1").status_code,
        )
        self.assertEqual(
            400,
            self.post("/accounts/1/status", disabled="2").status_code,
        )
        self.assertEqual(
            409,
            self.post("/accounts/999/status", disabled="1").status_code,
        )
    def test_repeated_account_status_does_not_change_session_version(self):
        self.use("admin")
        member_id = list(ROLES).index("member") + 1

        self.post(f"/accounts/{member_id}/status", disabled="1")

        with app.app_context():
            version_before = db().execute(
                "SELECT version FROM session_versions WHERE member=?",
                (member_id,),
            ).fetchone()["version"]

        response = self.post(
            f"/accounts/{member_id}/status", disabled="1"
        )
        self.assertEqual(409, response.status_code)

        with app.app_context():
            version_after = db().execute(
                "SELECT version FROM session_versions WHERE member=?",
                (member_id,),
            ).fetchone()["version"]
            self.assertEqual(version_before, version_after)
    def test_suspending_account_unassigns_only_open_issues(self):
        member_id = list(ROLES).index("member") + 1
        tech_id = list(ROLES).index("tech") + 1

        self.use("stock")
        self.post(
            "/assets", tag="SUSPEND-01", title="Camera", category="Media"
        )

        with app.app_context(), db():
            db().executemany(
                """INSERT INTO issues
                   (asset, reporter, description, owner, resolution, closed)
                   VALUES(1, ?, ?, ?, ?, ?)""",
                [
                    (tech_id, "Open issue report", member_id, None, None),
                    (
                        tech_id, "Closed issue report", member_id,
                        "Already fixed", "2026-12-01",
                    ),
                ],
            )

        self.use("admin")
        response = self.post(
            f"/accounts/{member_id}/status", disabled="1"
        )
        self.assertIn("Access updated", response.text)

        with app.app_context():
            issues = db().execute(
                "SELECT owner, closed FROM issues ORDER BY id"
            ).fetchall()
            self.assertIsNone(issues[0]["owner"])
            self.assertEqual(member_id, issues[1]["owner"])
            self.assertIsNotNone(issues[1]["closed"])
    def test_reactivation_does_not_reassign_open_issues(self):
        member_id = list(ROLES).index("member") + 1
        tech_id = list(ROLES).index("tech") + 1

        self.use("stock")
        self.post(
            "/assets", tag="REACT-01", title="Camera", category="Media"
        )

        with app.app_context(), db():
            db().execute(
                """INSERT INTO issues
                   (asset, reporter, description, owner)
                   VALUES(1, ?, ?, ?)""",
                (tech_id, "Camera needs repair", member_id),
            )

        self.use("admin")
        self.post(f"/accounts/{member_id}/status", disabled="1")
        self.post(f"/accounts/{member_id}/status", disabled="0")

        with app.app_context():
            issue = db().execute(
                "SELECT owner FROM issues WHERE asset=1"
            ).fetchone()
            self.assertIsNone(issue["owner"])
    def test_account_status_updates_and_logs_activity(self):
        self.use("admin")
        member_id = list(ROLES).index("member") + 1

        suspended = self.post(
            f"/accounts/{member_id}/status", disabled="1"
        )
        self.assertIn("Access updated", suspended.text)

        with app.app_context():
            profile = db().execute(
                "SELECT disabled FROM access_profiles WHERE member=?",
                (member_id,),
            ).fetchone()
            self.assertEqual(1, profile["disabled"])

            version = db().execute(
                "SELECT version FROM session_versions WHERE member=?",
                (member_id,),
            ).fetchone()
            self.assertEqual(1, version["version"])

            activity = db().execute(
                "SELECT actor, event FROM activity ORDER BY id DESC LIMIT 1"
            ).fetchone()
            self.assertEqual(list(ROLES).index("admin") + 1, activity["actor"])
            self.assertIn(f"Suspended account #{member_id}", activity["event"])

        reactivated = self.post(
            f"/accounts/{member_id}/status", disabled="0"
        )
        self.assertIn("Access updated", reactivated.text)

        with app.app_context():
            profile = db().execute(
                "SELECT disabled FROM access_profiles WHERE member=?",
                (member_id,),
            ).fetchone()
            self.assertEqual(0, profile["disabled"])

            version = db().execute(
                "SELECT version FROM session_versions WHERE member=?",
                (member_id,),
            ).fetchone()
            self.assertEqual(2, version["version"])
    def test_admin_workspace_shows_account_status(self):
        self.use("admin")
        member_id = list(ROLES).index("member") + 1

        self.post(f"/accounts/{member_id}/status", disabled="1")

        response = self.client.get("/work/admin")

        self.assertEqual(200, response.status_code)
        self.assertIn("Suspended", response.text)
        self.assertIn("Active", response.text)
        self.assertIn("Account access", response.text)
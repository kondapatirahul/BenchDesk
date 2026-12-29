import tempfile
import unittest
from pathlib import Path

from app import app, create_user, db


class Portal(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(app.config.update, DATABASE=app.config['DATABASE'], TESTING=app.testing)
        app.config.update(DATABASE=Path(folder.name) / "desk.db", TESTING=True)
        self.client = app.test_client()

    def post(self, path, **fields):
        self.client.get("/")
        with self.client.session_transaction() as state:
            fields["csrf"] = state["csrf"]
        return self.client.post(path, data=fields, follow_redirects=True)

    def signin(self, staff=False):
        with app.app_context():
            create_user("staffer" if staff else "reader", "local-test-123", staff)
        return self.post("/login", name="staffer" if staff else "reader",
                         password="local-test-123", portal="1")

    def test_guest_navigation(self):
        for url in ["/", "/register", "/login", "/static/camera.svg"]:
            with self.client.get(url) as response:
                self.assertEqual(response.status_code, 200)
        for url in ["/dashboard", "/staff", "/member", "/inventory"]:
            self.assertEqual(self.client.get(url).location, "/login")

    def test_member_session(self):
        result = self.signin()
        self.assertEqual(result.request.path, "/member")
        for url in ["/staff", "/inventory"]:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.post("/logout")
        self.assertEqual(self.client.get("/member").location, "/login")

    def test_registration_and_login(self):
        data = dict(name="student", password="example-user-123", portal="1")
        self.assertEqual(self.post("/register", **data).request.path, "/login")
        self.assertIn("Invalid username", self.post("/login", name="student", password="bad").text)
        self.assertEqual(self.post("/login", **data).request.path, "/member")

    def test_inventory_seed(self):
        runner = app.test_cli_runner()
        for count in [8, 0]:
            result = runner.invoke(args=["sample-inventory"])
            self.assertIn(f"Added {count} items", result.output)
        self.assertEqual(self.signin(True).request.path, "/staff")
        self.assertIn("Photography", self.client.get("/inventory").text)
        self.post("/borrow/1")
        self.assertIn("Mirrorless camera", self.client.get("/staff").text)
        self.assertIn("1 of 2 available", self.client.get("/inventory").text)

    def test_member_privacy(self):
        self.signin()
        self.client.application.test_cli_runner().invoke(args=["sample-inventory"])
        self.post("/borrow/1")
        self.post("/logout")
        self.signin(True)
        self.assertIn("reader", self.client.get("/staff").text)
        self.assertNotIn("reader", self.client.get("/member").text)

    def test_bad_inputs(self):
        self.signin(True)
        self.assertEqual(self.post("/borrow/9999999999999999999999").status_code, 404)
        self.assertEqual(self.client.post("/assets").status_code, 400)
        self.assertEqual(self.client.get("/unknown").status_code, 404)

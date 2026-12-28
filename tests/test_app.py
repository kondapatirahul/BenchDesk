import tempfile
import unittest
from pathlib import Path
from app import app, db


class Desk(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        from werkzeug.security import generate_password_hash

        if hasattr(__import__("app"), "generate_password_hash"):
            hasher = patch(
                "app.generate_password_hash",
                side_effect=lambda value: generate_password_hash(
                    value, method="pbkdf2:sha256:1000"
                ),
            )
            hasher.start()
            self.addCleanup(hasher.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app.config.update(TESTING=True, DATABASE=Path(folder.name) / "test.db")
        self.client = app.test_client()

    def test_ready(self):
        self.assertTrue(self.client.get("/health").json["ready"])

    def test_home(self):
        self.assertIn(b"BenchDesk", self.client.get("/").data)

    def post(self, path, **fields):
        self.client.get("/")
        with self.client.session_transaction() as state:
            fields["csrf"] = state["csrf"]
        return self.client.post(path, data=fields, follow_redirects=True)

    def user(self, name="alex", staff=False):
        from app import create_user

        with app.app_context():
            create_user(name, "test-pass-123", staff)
        return self.post("/login", name=name, password="test-pass-123")

    def test_csrf(self):
        self.assertEqual(self.client.post("/login").status_code, 400)

    def test_member(self):
        fields = dict(name="alex", password="test-pass-123", staff="1")
        self.post("/register", **fields)
        self.assertIn(b"taken", self.post("/register", **fields).data)
        self.assertIn(b"Member", self.post("/login", **fields).data)
        self.assertIn(b"Sign in", self.post("/logout").data)

    def test_bad_password(self):
        self.user()
        self.post("/logout")
        self.assertIn(
            b"Invalid", self.post("/login", name="alex", password="wrong").data
        )

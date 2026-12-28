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

import os
import secrets
import sqlite3
from pathlib import Path

from flask import Flask, g, render_template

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
        g.conn.execute("PRAGMA foreign_keys=ON")
        g.conn.executescript(Path(app.root_path, "schema.sql").read_text())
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
    return render_template("home.html")

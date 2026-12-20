"""Две вкладки изменяют один и тот же контакт."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier
import sys
import tempfile
import sqlite3

src = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(src))
from app import create_app

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "test.db"
    app = create_app({"TESTING": True, "DATABASE": str(path), "DEMO": True})

    def prepare():
        client = app.test_client()
        client.get("/contacts/1/edit")
        with client.session_transaction() as session:
            token = session["csrf"]
        return client, token

    clients = [prepare() for i in range(2)]

    def update(index):
        client, token = clients[index]
        new_email = f"change{round_no}_{index}@example.org"
        data = dict(
            name="Анна",
            phone="+1 202 555 0101",
            email=new_email,
            circle="Работа",
            csrf=token,
            revision=revision,
        )
        barrier.wait()
        res = client.post("/contacts/1/edit", data=data)
        return res.status_code, new_email

    with closing(sqlite3.connect(path)) as db, ThreadPoolExecutor(2) as pool:
        for round_no in range(30):
            revision = db.execute("SELECT revision FROM contacts WHERE id=1").fetchone()[0]
            barrier = Barrier(2)
            result = sorted(pool.map(update, (0, 1)))
            assert [r[0] for r in result] == [303, 409], result
            assert db.execute("SELECT revision,email FROM contacts WHERE id=1").fetchone() == (
                revision + 1,
                result[0][1],
            )
        print("30 simultaneous saves, all 30 stale conflicts detected, no records lost")

"""Запуск: python -m unittest -v. Каждый тест получает временный файл SQLite."""

import io
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from app import create_app
from db import db
from logic import shortest_path

CONTACT = {
    "name": "Ася Орлова",
    "phone": "+1 (202) 555-0146",
    "email": "asya@example.org",
    "circle": "Работа",
}


class SunTouchTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config = dict(TESTING=True, DATABASE=str(Path(directory.name) / "test.db"), DEMO=False)
        self.app = create_app(self.config)
        self.client = self.app.test_client()
        self.client.get("/")
        with self.client.session_transaction() as session:
            self.token = session["csrf"]

    def post(self, url, expected=303, **fields):
        response = self.client.post(url, data={"csrf": self.token, **fields})
        self.assertEqual(response.status_code, expected, url)
        return response

    def add(self, name=CONTACT["name"], **kwargs):
        data = {**CONTACT, "name": name, **kwargs}
        return self.post("/contacts/new", **data).location

    def scalar(self, sql):
        with self.app.app_context():
            return db().execute(sql).fetchone()[0]

    def test_empty_pages(self):
        for url in ("/", "/contacts", "/contacts/new", "/graph", "/reminders"):
            with self.subTest(page=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get("/contacts/50").status_code, 404)

    def test_crud_and_restart(self):
        url = self.add()
        self.assertEqual(url, "/contacts/1")
        self.assertIn("Ася Орлова", self.client.get("/contacts").text)
        self.post(url + "/edit", revision="1", **{**CONTACT, "name": "Ася Смирнова"})
        another_client = create_app(self.config).test_client()
        self.assertIn("Ася Смирнова", another_client.get(url).text)
        self.post(url + "/delete")
        self.assertEqual(another_client.get(url).status_code, 404)

    def test_invalid_input_preserves_original(self):
        url = self.add()
        for key, bad in [
            ("phone", "123"),
            ("phone", "abcdefghi"),
            ("name", "  "),
            ("circle", "?"),
            ("email", "a@b"),
            ("name", "а" * 81),
            ("note", "x" * 1501),
        ]:
            with self.subTest(field=key):
                self.post(url + "/edit", 422, revision="1", **{**CONTACT, key: bad})
        self.assertEqual(self.scalar("SELECT name FROM contacts"), CONTACT["name"])

    def test_search_and_favorites(self):
        url = self.add()
        for query in ("АСЯ", "ОрЛоВа", "5550146", "asya@"):
            self.assertIn(
                "Ася Орлова", self.client.get("/contacts", query_string={"q": query}).text
            )
        self.post(url + "/favorite")
        for group in ("Работа", "Избранные", "Давно не общались"):
            self.assertIn(
                "Ася Орлова", self.client.get("/contacts", query_string={"circle": group}).text
            )

    def test_untrusted_text_and_missing_token(self):
        self.assertEqual(self.client.post("/contacts/new", data=CONTACT).status_code, 400)
        url = self.add("O'Neil <script>alert(1)</script>")
        self.assertIn("&lt;script&gt;", self.client.get(url).text)
        self.assertNotIn("<script>alert", self.client.get("/graph").text)
        self.assertEqual(self.client.get(url + "/delete").status_code, 405)

    def test_cascade_and_undirected_links(self):
        one, two = self.add(), self.add("Дима")
        self.post(two + "/links", other=1, label="Друзья")
        self.post(one + "/links", other=2, label="Коллеги")
        self.assertEqual(self.scalar("SELECT count(*) FROM links"), 1)
        self.assertEqual(self.scalar("SELECT label FROM links WHERE a=1 AND b=2"), "Друзья")
        self.post(one + "/links", 400, other=1, label="Друзья")
        self.post(one + "/links", 404, other=9, label="Друзья")
        self.post(one + "/history", day="2025-01-01", kind="Звонок")
        self.post("/reminders", contact_id=1, due="2025-02-01", task="Встреча")
        self.post(one + "/delete")
        for table in ("links", "interactions", "reminders"):
            self.assertEqual(self.scalar(f"SELECT count(*) FROM {table}"), 0)
        self.assertEqual(self.client.get(two).status_code, 200)

    def test_database_guards(self):
        self.add()
        with self.app.app_context():
            for pair in [(1, 1), (1, 42)]:
                with self.assertRaises(sqlite3.IntegrityError), db() as conn:
                    conn.execute("INSERT INTO links VALUES (?,?,'Коллеги')", pair)

    def test_history_dates(self):
        url = self.add()
        today = date.today()
        for day in ("2026-02-30", str(today + timedelta(days=1))):
            self.post(url + "/history", 400, day=day, kind="Встреча")
        self.post(url + "/history", day=str(today - timedelta(days=30)), kind="Встреча")
        old = "/contacts?circle=Давно+не+общались"
        self.assertIn("Ася Орлова", self.client.get(old).text)
        self.post(url + "/history", day=str(today), kind="Звонок")
        self.assertNotIn("Ася Орлова", self.client.get(old).text)
        self.post("/history/2/delete")
        self.assertIn("Ася Орлова", self.client.get(old).text)

    def test_reminder_lifecycle(self):
        self.add()
        self.post("/reminders", contact_id=1, due="2020-06-07", task="Позвонить")
        self.assertIn("Позвонить", self.client.get("/").text)
        self.post("/reminders/1/done")
        self.assertNotIn("Позвонить", self.client.get("/").text)
        self.assertIn("Позвонить", self.client.get("/reminders?status=done").text)
        self.assertEqual(self.scalar("SELECT count(*) FROM interactions"), 0)
        self.post("/reminders/1/restore")
        self.assertIn("Позвонить", self.client.get("/reminders").text)
        self.post("/reminders/1/delete")
        self.assertEqual(self.scalar("SELECT count(*) FROM reminders"), 0)

    def test_photos(self):
        self.post("/contacts/new", 422, **CONTACT, photo=(io.BytesIO(b"bad"), "file.jpg"))
        data = (Path(__file__).parents[1] / "static/portraits/0.jpg").read_bytes()
        url = self.add(photo=(io.BytesIO(data), "image.jpg"))
        self.assertEqual(self.client.get("/photos/1").mimetype, "image/jpeg")
        self.post(url + "/delete")
        self.assertEqual(self.client.get("/photos/1").status_code, 404)

    def test_demo_route_and_no_reseeding(self):
        config = {**self.config, "DEMO": True, "DATABASE": self.config["DATABASE"] + ".demo"}
        app = create_app(config)
        with app.app_context(), db() as conn:
            edges = conn.execute("SELECT a,b FROM links").fetchall()
            self.assertEqual(len(edges), 22)
            self.assertEqual(shortest_path(edges, 5, 12), [5, 2, 1, 3, 12])
            conn.execute("DELETE FROM contacts")
        with create_app(config).app_context():
            self.assertEqual(db().execute("SELECT count(*) FROM contacts").fetchone()[0], 0)


class GraphTests(unittest.TestCase):
    def test_shortest_path_cycle_and_island(self):
        edges = [dict(a=a, b=b) for a, b in [(1, 2), (2, 3), (3, 4), (1, 5), (4, 5)]]
        self.assertEqual(shortest_path(edges, 4, 1), [4, 5, 1])
        self.assertEqual(shortest_path(edges, 4, 4), [4])
        self.assertEqual(shortest_path(edges, 4, 6), [])

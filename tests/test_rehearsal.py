"""Дополнительные случаи при показе локального приложения в двух вкладках."""

from contextlib import closing
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app

SAMPLE = dict(
    name="Артём Волков", phone="+7 (999) 100-00-01", email="art@example.org", circle="Друзья"
)


class DemoTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "demo.db"
        self.cfg = dict(TESTING=True, DATABASE=str(self.path), DEMO=False)
        self.app = create_app(self.cfg)
        self.client = self.app.test_client()
        self.client.get("/contacts/new")
        with self.client.session_transaction() as session:
            self.token = session["csrf"]

    def post(self, url, **data):
        return self.client.post(url, data={"csrf": self.token, **data})

    def test_form_survives_restart(self):
        # Во время показа перезапустили сервер, страница уже была открыта.
        restarted = create_app(self.cfg)
        browser = restarted.test_client()
        key = self.app.config["SESSION_COOKIE_NAME"]
        cookie = self.client.get_cookie(key)
        browser.set_cookie(key, cookie.value)
        response = browser.post("/contacts/new", data={"csrf": self.token, **SAMPLE})
        self.assertEqual(response.status_code, 303)

    def test_local_databases_use_separate_sessions(self):
        # Cookie хоста общие для разных портов. Две адресные книги на одном компьютере.
        cfg = {**self.cfg, "DATABASE": str(self.path.parent / "personal.db")}
        other = create_app(cfg)
        self.assertNotEqual(
            self.app.config["SESSION_COOKIE_NAME"], other.config["SESSION_COOKIE_NAME"]
        )

    def test_find_contact_by_russian_name(self):
        self.assertEqual(self.post("/contacts/new", **SAMPLE).status_code, 303)
        for q in ["Артем", "Волков Артём", "Артём  Волков"]:
            with self.subTest(q=q):
                response = self.client.get("/contacts", query_string={"q": q})
                self.assertIn('href="/contacts/1', response.text)

    def test_copied_number(self):
        data = {**SAMPLE, "phone": "+7\u00a0(999)\u202f100\u201100\u201101"}
        self.assertEqual(self.post("/contacts/new", **data).status_code, 303)
        with closing(sqlite3.connect(self.path)) as conn:
            phone = conn.execute("SELECT phone FROM contacts").fetchone()[0]
            self.assertEqual(re.sub(r"\D", "", phone), "79991000001")

    def test_multiline_notes_at_limit(self):
        # Браузер сериализует один символ переноса как CRLF.
        result = self.post("/contacts/new", **SAMPLE, note="abcde\r\n" * 249 + "abcdef")
        self.assertEqual(result.status_code, 303)

    def test_multiline_history_at_limit(self):
        self.post("/contacts/new", **SAMPLE)
        note = "abcd\r\n" * 99 + "abcde"
        result = self.post("/contacts/1/history", kind="Звонок", note=note, day="2023-08-14")
        self.assertEqual(result.status_code, 303)

    def test_inactive_path_does_not_change_start(self):
        # Старый адрес удалённого контакта не должен предлагать другого посредника.
        for name in ("А", "Б", "В"):
            self.assertEqual(
                self.post("/contacts/new", **{**SAMPLE, "name": name}).status_code, 303
            )
        self.post("/contacts/1/links", other=2, label="Коллеги")
        self.post("/contacts/3/delete")
        response = self.client.get("/graph?focus=3&end=2", follow_redirects=True)
        self.assertNotIn('<ol class="route">', response.text)

    def test_both_orientations_and_completed_reminder_disappear_on_delete(self):
        # Проверяем каскад для обеих ориентаций рёбер.
        for name in ("А", "Б", "В"):
            self.assertEqual(
                self.post("/contacts/new", **{**SAMPLE, "name": name}).status_code, 303
            )
        self.post("/contacts/1/links", other=2, label="Друзья")
        self.post("/contacts/3/links", other=2, label="Коллеги")
        self.post("/contacts/3/links", other=1, label="Коллеги")
        self.post("/contacts/2/history", day="2022-01-05", kind="Звонок", note="Важная запись")
        self.post("/reminders", contact_id=2, due="2024-01-01", task="Позвонить")
        self.post("/reminders/1/done")
        self.assertEqual(self.post("/contacts/2/delete").status_code, 303)
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(conn.execute("SELECT a,b FROM links").fetchall(), [(1, 3)])
            self.assertEqual(conn.execute("SELECT * FROM interactions").fetchall(), [])
            self.assertEqual(conn.execute("SELECT * FROM reminders").fetchall(), [])

    def test_conflict_keeps_latest_update(self):
        self.post("/contacts/new", **SAMPLE)
        route = "/contacts/1/edit"
        self.assertIn('name="revision" value="1"', self.client.get(route).text)
        new_data = {**SAMPLE, "phone": "89112223344"}
        self.assertEqual(self.post(route, revision=1, **new_data).status_code, 303)
        stale = self.post(route, revision=1, **SAMPLE)
        self.assertEqual(stale.status_code, 409)
        self.assertIn("другой вкладке", stale.text)
        self.assertIn(new_data["phone"], self.client.get("/contacts/1").text)

    def test_edit_reminder_and_undo(self):
        self.post("/contacts/new", **SAMPLE)
        self.post("/reminders", contact_id=1, task="Позвонить", due="2026-03-01")
        self.post("/reminders/1/edit", task="Написать", due="2026-03-02")
        self.assertIn("Написать", self.client.get("/reminders").text)
        self.post("/reminders/1/done", source="home")
        self.assertIn("/reminders/1/restore", self.client.get("/").text)
        self.post("/reminders/1/restore", source="home")
        self.assertIn("Написать", self.client.get("/reminders").text)

    def test_first_contact_and_empty_graph(self):
        self.assertNotIn("Найти путь", self.client.get("/graph").text)
        self.post("/contacts/new", **SAMPLE)
        self.assertIn("Добавить второй контакт", self.client.get("/graph").text)
        self.post("/contacts/1/delete")
        self.assertIn("Здесь появятся ваши знакомства", self.client.get("/graph").text)

    def test_graph_shortcut_returns_to_pair(self):
        self.post("/contacts/new", **SAMPLE)
        self.post("/contacts/new", **{**SAMPLE, "name": "Михаил"})
        result = self.post("/contacts/2/links", other=1, label="Друзья", source="graph")
        self.assertIn("Прямая связь", self.client.get(result.location).text)
        result = self.post("/contacts/2/links/1/delete", source="graph")
        self.assertIn("Путь не найден", self.client.get(result.location).text)


if __name__ == "__main__":
    unittest.main()

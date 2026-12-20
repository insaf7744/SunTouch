import tempfile
import unittest
from pathlib import Path

from app import create_app
from db import db
from models import ContactRow, InteractionRow, LinkRow, PhotoRow, ReminderRow


class ContactsApiTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.app = create_app({
            "TESTING": True,
            "DATABASE": str(Path(directory.name) / "api.db"),
            "DEMO": False,
        })
        self.client = self.app.test_client()
        self.contact = {
            "name": "Маша Орлова",
            "phone": "+7 900 000-00-01",
            "email": "masha@example.org",
            "circle": "Работа",
        }

    def create(self):
        return self.client.post("/api/v1/contacts", json=self.contact)

    def test_create_list_filter_update_and_delete(self):
        created = self.create()
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.headers["Location"], "/api/v1/contacts/1")
        self.assertEqual(created.json["revision"], 1)

        listing = self.client.get("/api/v1/contacts?q=9000000001")
        self.assertEqual([row["id"] for row in listing.json], [1])
        self.assertEqual(self.client.get("/api/v1/contacts/1").json["name"], "Маша Орлова")

        updated = self.client.put(
            "/api/v1/contacts/1",
            json={**self.contact, "name": "Маша Смирнова", "revision": 1},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json["revision"], 2)
        stale = self.client.put(
            "/api/v1/contacts/1",
            json={**self.contact, "revision": 1},
        )
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(self.client.get("/api/v1/contacts/1").json["name"], "Маша Смирнова")

        deleted = self.client.delete("/api/v1/contacts/1")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get("/api/v1/contacts/1").status_code, 404)

    def test_validation_content_type_and_docs(self):
        invalid = self.client.post("/api/v1/contacts", json={**self.contact, "phone": "123"})
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(invalid.json["error"]["fields"][0]["field"], "phone")
        self.assertEqual(self.client.post("/api/v1/contacts", data="{}").status_code, 415)
        self.assertEqual(
            self.client.post("/api/v1/contacts", data="{", content_type="application/json").status_code,
            400,
        )
        self.assertEqual(self.client.get("/api/docs").status_code, 200)
        missing = self.client.get("/api/v1/missing")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json["error"]["code"], "HTTP_404")
        spec = self.client.get("/api/openapi.json")
        self.assertEqual(spec.status_code, 200)
        self.assertIn("/api/v1/contacts/{contact_id}", spec.json["paths"])

    def test_orm_relationships_and_delete_cascade(self):
        self.create()
        self.client.post("/api/v1/contacts", json={**self.contact, "name": "Дима Белый"})
        sessions = self.app.extensions["suntouch_sessions"]
        with sessions.begin() as session:
            first = session.get(ContactRow, 1)
            first.photo_asset = PhotoRow(jpeg=b"jpeg")
            first.interactions.append(InteractionRow(day="2026-12-19", kind="Звонок", note=""))
            first.reminders.append(ReminderRow(due="2026-12-20", task="Написать", done=0))
            first.links_as_a.append(LinkRow(b=2, label="Общий проект"))

        self.assertEqual(self.client.delete("/api/v1/contacts/1").status_code, 204)
        with self.app.app_context():
            for table in ("photos", "interactions", "reminders", "links"):
                self.assertEqual(db().execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)
            self.assertEqual(db().execute("SELECT count(*) FROM contacts").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()

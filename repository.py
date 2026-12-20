"""Доступ к карточкам через SQLAlchemy. Вьюхи не знают о таблицах и сессиях."""

from typing import Protocol

from sqlalchemy import delete, select, update
from sqlalchemy.orm import sessionmaker

from models import ContactRow, PhotoRow


CONTACT_FIELDS = ("name", "phone", "email", "role", "circle", "note", "favorite")


class ContactRepository(Protocol):
    """Контракт хранилища для сервиса контактов и его тестовых замен."""

    def get_contact(self, contact_id: int) -> dict | None: ...
    def list_contacts(self) -> list[dict]: ...
    def save_contact(self, data: dict, photo_bytes: bytes | None, remove_photo: bool) -> int | None: ...
    def delete_contact(self, contact_id: int) -> str | None: ...


class SqlAlchemyContactRepository:
    """ORM-репозиторий; схема остаётся совместима с SQLite-файлами SunTouch."""

    def __init__(self, sessions: sessionmaker):
        self._sessions = sessions

    @staticmethod
    def _as_dict(row: ContactRow) -> dict:
        return {
            "id": row.id,
            "name": row.name,
            "phone": row.phone,
            "email": row.email,
            "role": row.role,
            "circle": row.circle,
            "note": row.note,
            "photo": row.photo,
            "revision": row.revision,
            "favorite": row.favorite,
        }

    def get_contact(self, contact_id: int) -> dict | None:
        with self._sessions() as session:
            row = session.get(ContactRow, contact_id)
            return self._as_dict(row) if row else None

    def list_contacts(self) -> list[dict]:
        with self._sessions() as session:
            rows = session.scalars(select(ContactRow)).all()
            return [self._as_dict(row) for row in rows]

    def save_contact(
        self, data: dict, photo_bytes: bytes | None = None, remove_photo: bool = False
    ) -> int | None:
        values = {field: data[field] for field in CONTACT_FIELDS}
        with self._sessions.begin() as session:
            if "id" not in data:
                row = ContactRow(**values)
                session.add(row)
                session.flush()
                contact_id = row.id
            else:
                contact_id = int(data["id"])
                result = session.execute(
                    update(ContactRow)
                    .where(
                        ContactRow.id == contact_id,
                        ContactRow.revision == int(data["revision"]),
                    )
                    .values(**values, revision=ContactRow.revision + 1)
                )
                if result.rowcount == 0:
                    return None

            if photo_bytes:
                asset = session.get(PhotoRow, contact_id)
                if asset is None:
                    session.add(PhotoRow(contact_id=contact_id, jpeg=photo_bytes))
                else:
                    asset.jpeg = photo_bytes
                session.execute(
                    update(ContactRow)
                    .where(ContactRow.id == contact_id)
                    .values(photo=f"/photos/{contact_id}")
                )
            elif remove_photo:
                session.execute(delete(PhotoRow).where(PhotoRow.contact_id == contact_id))
                session.execute(
                    update(ContactRow)
                    .where(ContactRow.id == contact_id)
                    .values(photo=None)
                )
        return contact_id

    def delete_contact(self, contact_id: int) -> str | None:
        with self._sessions.begin() as session:
            row = session.get(ContactRow, contact_id)
            if row is None:
                return None
            name = row.name
            session.delete(row)
            return name

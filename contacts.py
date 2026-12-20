"""Сервис контактов: общая бизнес-логика для HTML-страниц и REST API."""

from collections.abc import Mapping

from logic import clean_phone, contact_errors
from repository import ContactRepository


class ContactValidationError(ValueError):
    def __init__(self, errors: dict[str, str]):
        super().__init__("Проверьте поля контакта")
        self.errors = errors


class ContactConflictError(RuntimeError):
    """Версия карточки устарела или контакт уже удалён."""


class ContactDraftBuilder:
    """Собирает один нормализованный DTO из данных HTML-формы или JSON."""

    FIELDS = ("name", "phone", "email", "role", "circle", "note")

    def __init__(self):
        self._data = {field: "" for field in self.FIELDS}
        self._data.update(favorite=0)

    def from_mapping(self, source: Mapping):
        for field in self.FIELDS:
            value = source.get(field, "")
            self._data[field] = str(value or "").strip()
        self._data["phone"] = clean_phone(self._data["phone"])
        self._data["note"] = self._data["note"].replace("\r\n", "\n")
        return self

    def favorite(self, enabled: bool):
        self._data["favorite"] = int(bool(enabled))
        return self

    def identity(self, contact_id: int | None, revision: int | None = None):
        if contact_id is not None:
            self._data["id"] = int(contact_id)
        if revision is not None:
            self._data["revision"] = int(revision)
        return self

    def build(self) -> dict:
        return dict(self._data)


class ContactService:
    """Facade над репозиторием: проверка полей, версии и CRUD одной карточки."""

    def __init__(self, repository: ContactRepository):
        self.repository = repository

    def get(self, contact_id: int) -> dict | None:
        return self.repository.get_contact(contact_id)

    def list(self) -> list[dict]:
        people = self.repository.list_contacts()
        return sorted(people, key=lambda person: person["name"].casefold())

    def save(
        self, data: dict, photo_bytes: bytes | None = None, remove_photo: bool = False
    ) -> int:
        errors = contact_errors(data)
        if errors:
            raise ContactValidationError(errors)
        contact_id = self.repository.save_contact(data, photo_bytes, remove_photo)
        if contact_id is None:
            raise ContactConflictError("Карточка уже изменилась. Откройте свежую версию.")
        return contact_id

    def delete(self, contact_id: int) -> str | None:
        return self.repository.delete_contact(contact_id)

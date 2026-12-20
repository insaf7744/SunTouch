import unittest
from unittest.mock import Mock

from contacts import ContactDraftBuilder, ContactService, ContactValidationError
from logic import ContactSearch
from repository import ContactRepository
from validation import ContactValidationChain
from logic import CIRCLES


VALID = {
    "name": "Маша Орлова",
    "phone": "+7 900 000-00-01",
    "email": "masha@example.org",
    "role": "Дизайнер",
    "circle": "Работа",
    "note": "",
    "favorite": 0,
}


class ContactBuilderTests(unittest.TestCase):
    def test_normalizes_a_form_or_json_mapping(self):
        contact = (
            ContactDraftBuilder()
            .from_mapping({**VALID, "phone": "  +7 900 000‐00‐01  ", "note": "один\r\nдва"})
            .favorite(True)
            .build()
        )
        self.assertEqual(contact["phone"], "+7 900 000-00-01")
        self.assertEqual(contact["note"], "один\nдва")
        self.assertEqual(contact["favorite"], 1)


class ContactFacadeTests(unittest.TestCase):
    def test_service_validates_and_calls_the_repository(self):
        repository = Mock(spec=ContactRepository)
        repository.save_contact.return_value = 7
        service = ContactService(repository)

        self.assertEqual(service.save(VALID), 7)
        repository.save_contact.assert_called_once_with(VALID, None, False)

    def test_invalid_contact_never_reaches_storage(self):
        repository = Mock(spec=ContactRepository)
        service = ContactService(repository)

        with self.assertRaises(ContactValidationError):
            service.save({**VALID, "email": "broken"})
        repository.save_contact.assert_not_called()


class ContactSearchStrategyTests(unittest.TestCase):
    def test_text_and_phone_searches_share_one_entry_point(self):
        search = ContactSearch()
        self.assertTrue(search.matches(VALID, "орлова маша"))
        self.assertTrue(search.matches(VALID, "9000000001"))
        self.assertFalse(search.matches(VALID, "not-found"))


class ContactValidationChainTests(unittest.TestCase):
    def test_chain_reports_independent_field_errors_together(self):
        data = {**VALID, "name": "", "phone": "123", "circle": "Unknown"}
        errors = ContactValidationChain(CIRCLES).validate(data)
        self.assertEqual(set(errors), {"name", "phone", "circle"})


if __name__ == "__main__":
    unittest.main()

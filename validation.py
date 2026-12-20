"""Последовательная проверка полей: каждое правило отвечает за одну причину отказа."""

import re


class ValidationHandler:
    def __init__(self, next_handler=None):
        self.next_handler = next_handler

    def set_next(self, handler):
        self.next_handler = handler
        return handler

    def handle(self, data: dict, errors: dict | None = None) -> dict:
        errors = {} if errors is None else errors
        self.check(data, errors)
        if self.next_handler:
            return self.next_handler.handle(data, errors)
        return errors

    def check(self, data: dict, errors: dict) -> None:
        raise NotImplementedError


class NameHandler(ValidationHandler):
    def check(self, data, errors):
        if not 1 <= len(data["name"]) <= 80:
            errors["name"] = "Укажите имя до 80 символов."


class PhoneHandler(ValidationHandler):
    def check(self, data, errors):
        phone = data["phone"]
        digits = re.sub(r"\D", "", phone)
        if (
            len(phone) > 30
            or not re.fullmatch(r"\+?[0-9() .-]+", phone)
            or not 7 <= len(digits) <= 15
            or phone.count("(") != phone.count(")")
            or "(" in re.sub(r"\([0-9 ]+\)", "", phone)
        ):
            errors["phone"] = "Нужно от 7 до 15 цифр. Можно добавить +, скобки и дефисы."


class EmailHandler(ValidationHandler):
    def check(self, data, errors):
        email = data["email"]
        domain = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
        if (
            len(email) > 254
            or len(email.split("@")[0]) > 64
            or email.startswith(".")
            or ".." in email
            or ".@" in email
            or not re.fullmatch(
                rf"[a-zA-Z0-9.!#$%&'*+/=?^_`{{|}}~-]+@{domain}(?:\.{domain})+", email
            )
        ):
            errors["email"] = "Укажите адрес вида name@example.org."


class CircleHandler(ValidationHandler):
    def __init__(self, circles, next_handler=None):
        super().__init__(next_handler)
        self.circles = circles

    def check(self, data, errors):
        if data["circle"] not in self.circles:
            errors["circle"] = "Выберите круг общения."


class LengthHandler(ValidationHandler):
    def check(self, data, errors):
        for field, limit in (("role", 90), ("note", 1500)):
            if len(data[field]) > limit:
                errors[field] = f"Максимум {limit} символов."


class ContactValidationChain:
    """Связывает проверки в цепочку и возвращает все ошибки за один проход."""

    def __init__(self, circles):
        name = NameHandler()
        phone = name.set_next(PhoneHandler())
        email = phone.set_next(EmailHandler())
        circle = email.set_next(CircleHandler(circles))
        circle.set_next(LengthHandler())
        self.first = name

    def validate(self, data: dict) -> dict[str, str]:
        return self.first.handle(data)

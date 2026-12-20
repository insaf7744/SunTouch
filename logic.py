"""Правила предметной области без Flask и SQL."""

import re
from collections import defaultdict, deque
from datetime import date
from typing import Protocol

CIRCLES = ("Работа", "Друзья", "Учёба", "Семья", "Другое")
KINDS = ("Встреча", "Звонок", "Переписка", "Видеозвонок")
LABELS = ("Коллеги", "Друзья", "Учились вместе", "Родственники", "Общий проект", "Знакомые")


def phone_digits(phone):
    return re.sub(r"\D", "", phone)


def clean_phone(phone):
    # Неразрывные пробелы и тире часто попадают в номер при копировании.
    return re.sub("[‐‑‒–—−]", "-", " ".join(phone.split()))


def phone_key(phone):
    digits = phone_digits(phone)
    if len(digits) == 11 and digits.startswith("8"):
        return "7" + digits[1:]
    return digits


class SearchStrategy(Protocol):
    def matches(self, person, query: str) -> bool: ...


class TextSearchStrategy:
    """Сопоставляет имя, почту, телефон в исходной записи и роль."""

    def matches(self, person, query):
        needle = query.casefold().replace("ё", "е")
        if any(
            needle in person[key].casefold().replace("ё", "е")
            for key in ("name", "email", "phone", "role")
        ):
            return True
        full_name = person["name"].casefold().replace("ё", "е")
        return all(part in full_name for part in needle.split())


class PhoneSearchStrategy:
    """Позволяет искать телефон без форматирования и с кодом 8/7."""

    def matches(self, person, query):
        digits = phone_digits(query)
        return bool(
            digits
            and not any(ch.isalpha() for ch in query)
            and (
                digits in phone_digits(person["phone"])
                or phone_key(query) == phone_key(person["phone"])
            )
        )


class ContactSearch:
    """Стратегии можно менять местами или расширять, не переписывая маршрут."""

    def __init__(self, strategies=None):
        self.strategies = strategies or (TextSearchStrategy(), PhoneSearchStrategy())

    def matches(self, person, query):
        return any(strategy.matches(person, query) for strategy in self.strategies)


_contact_search = ContactSearch()


def matches(person, query):
    """Поиск делегируется стратегиям текста и нормализованного номера."""
    return _contact_search.matches(person, query)


def contact_errors(data):
    from validation import ContactValidationChain

    return ContactValidationChain(CIRCLES).validate(data)


def valid_day(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def shortest_path(edges, start, end):
    """Исходный BFS для сравнения и тестов. Обработчик /graph использует graph.py."""
    neighbors = defaultdict(list)
    for edge in edges:
        a, b = edge["a"], edge["b"]
        neighbors[a].append(b)
        neighbors[b].append(a)

    queue = deque([start])
    parent = {start: None}
    while queue:
        vertex = queue.popleft()
        if vertex == end:
            path = []
            while vertex is not None:
                path.append(vertex)
                vertex = parent[vertex]
            return path[::-1]
        for other in neighbors[vertex]:
            if other not in parent:
                parent[other] = vertex
                queue.append(other)
    return []


def plural(n, one, few, many):
    if 11 <= n % 100 <= 14:
        return many
    return {1: one, 2: few, 3: few, 4: few}.get(n % 10, many)


def date_label(value, relative=True):
    day = date.fromisoformat(value)
    today = date.today()
    if relative:
        delta = (day - today).days
        if delta in (-1, 0, 1):
            return {-1: "Вчера", 0: "Сегодня", 1: "Завтра"}[delta]
    months = (
        "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
    )
    year = f" {day.year}" if day.year != today.year else ""
    return f"{day.day} {months[day.month - 1]}{year}"

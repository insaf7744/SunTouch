# SunTouch и лабораторные по программированию

## Тема проекта и программа курса

SunTouch — отдельный проект на 30 баллов по теме 2 «Приложение для управления контактами». Семь лабораторных — отдельная последовательность заданий, по 10 баллов каждая; их практическая часть построена вокруг текстовой RPG. В SunTouch перенесены подходы, которые полезны адресной книге: контракты и слои, builder, facade, strategy, chain of responsibility, тесты, REST и ORM. Примеры RPG относятся к отдельному учебному проекту.

Официальные задания опубликованы в [репозитории курса](https://github.com/tidbid-kt/tech-prog-2026). [Устройство графа и сравнение SQL-запросов](graph.md) разобраны на демобазе SunTouch.

## Требования проекта: тема 2

| Требование | Где показать в SunTouch |
| --- | --- |
| Список контактов | `GET /contacts`, `views.py`, `templates/contacts.html` |
| Создание контакта | `GET/POST /contacts/new`, `views.py`, `templates/form.html` |
| Редактирование | `POST /contacts/<id>/edit`, `views.py` |
| Удаление контакта | `POST /contacts/<id>/delete`; внешние ключи удаляют связанные записи |
| Хранение в SQL | SQLite, `schema.sql`, подключение и инициализация в `db.py` |
| Фронтенд с шаблонизатором | Jinja: `templates/base.html` и наследующие страницы |
| Серверная часть на Python | Flask: приложение в `app.py`, маршруты в `views.py`, правила в `logic.py` |

Для показа начните с `Demo.command`, затем выполните сценарий из `docs/verification.md`. В проекте клиентом служит браузер: он отправляет формы серверу Flask и получает HTML-страницы.

## Семь лабораторных курса

Официальная программа курса перечисляет семь отдельных работ: Git, ООП/SOLID, порождающие паттерны, структурные и поведенческие паттерны, автотесты, REST API и БД с ORM. Ниже — требования из заданий и проверяемые места именно в RPG-репозитории.

| № | Требование лабораторной | Реализация в отдельном RPG-проекте | Связь с SunTouch |
| --- | --- | --- | --- |
| 1. Git | Локальный и удалённый репозитории, коммиты, ветки `main` и `hotfix/task1`, слияние и push. | История Git, ветки и `README.md` в `tech-prog-labs-2026`. | Это навык ведения проекта, а не функция адресной книги. История изменений SunTouch доступна на GitHub. |
| 2. ООП и принципы проектирования | Абстракция, инкапсуляция, наследование, полиморфизм; разбор SOLID/DRY. | `labs/lab2/`: `Pet`, `Animal`, `Turtle`, `Parrot`, `Person`. | `ContactRepository` задаёт контракт, `ContactService` отделяет правила от HTTP, ORM-классы описывают сущности. Это перенос разделения ответственности на адресную книгу. |
| 3. Порождающие паттерны | Singleton, Builder, Factory Method, Abstract Factory, Prototype на RPG. | `labs/lab3/`: `Dice`, `Hero.Builder`, локации, фабрики стартовых наборов и каталог копируемых предметов. | `ContactDraftBuilder` собирает одинаково нормализованный DTO из HTML-формы или JSON. `create_app` — Flask application factory. Полный RPG-набор паттернов здесь не нужен. |
| 4. Структурные и поведенческие паттерны | Decorator, Proxy, Adapter, Facade; Strategy, Observer, Chain of Responsibility. | Игровые классы и демонстрация в `labs/lab3/`, запуск лабы — `labs/lab4/main.py`. | `ContactService` — общий Facade для форм и API; `ContactSearch` выбирает стратегии текстового и телефонного поиска; `ContactValidationChain` собирает правила проверки. Остальные RPG-паттерны не добавлялись искусственно. |
| 5. Автоматизированное тестирование | Минимум три тестовых класса, проверки паттернов, mock зависимости и общий запуск. | `tests/test_lab5_patterns.py`; запуск из корня RPG-проекта: `python -m pytest -q`. | В SunTouch 32 `unittest`: `tests/test_architecture.py` проверяет builder, facade с mock, стратегию и цепочку; `tests/test_api.py` — HTTP и ORM-связи. |
| 6. REST API | Операции через HTTP, повторное использование бизнес-логики, понятные ошибки, Swagger UI и интеграционные HTTP-тесты. | FastAPI: `labs/lab6/app.py`, `game_api.py`, `schemas.py`; `/docs`; `tests/test_lab6_api.py`. | JSON CRUD `/api/v1/contacts`, OpenAPI JSON и `/api/docs`; HTML и API вызывают общий сервис. Документация простая, без интерактивного Swagger UI. |
| 7. БД и ORM | Реляционная БД через ORM, связи сущностей и интеграционный тест сохранения/чтения. | SQLAlchemy-модели `labs/lab7/models.py`, репозиторий `labs/lab7/repository.py`, SQLite и `tests/test_lab7_sqlite.py`. | CRUD контактов проходит через SQLAlchemy ORM; модели описывают фото, связи, историю и задачи. Отчётные выборки страниц остаются параметризованным `sqlite3`. |

## Источники заданий

- [Общий список лабораторных курса](https://github.com/tidbid-kt/tech-prog-2026)
- [Лаба 1 — Git](https://github.com/tidbid-kt/tech-prog-2026/blob/main/labs/laba1/laba1.md)
- [Лаба 2 — ООП и принципы проектирования](https://github.com/tidbid-kt/tech-prog-2026/blob/main/labs/laba2/laba2.md)
- [Лаба 3 — порождающие паттерны](https://github.com/tidbid-kt/tech-prog-2026/blob/main/labs/laba3/laba3.md)
- [Лаба 4 — структурные и поведенческие паттерны](https://github.com/tidbid-kt/tech-prog-2026/blob/main/labs/laba4/laba4.md)
- [Лаба 5 — автоматизированное тестирование](https://github.com/tidbid-kt/tech-prog-2026/blob/main/labs/laba5/laba5.md)
- [Лаба 6 — REST API](https://github.com/tidbid-kt/tech-prog-2026/blob/main/labs/laba6/laba6.md)
- [Лаба 7 — БД и ORM](https://github.com/tidbid-kt/tech-prog-2026/blob/main/labs/laba7/laba7.md)

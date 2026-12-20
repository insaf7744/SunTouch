"""Одно соединение SQLite на HTTP-запрос."""

import sqlite3
from pathlib import Path

from flask import current_app, g


def db():
    if "connection" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.connection = conn
    return g.connection


def close_db(error=None):
    conn = g.pop("connection", None)
    if conn is not None:
        conn.close()


def initialize():
    from seed import populate
    from models import Base

    conn = db()
    conn.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
    # ORM-карта может создавать недостающие таблицы; DDL выше остаётся читаемой SQL-схемой.
    Base.metadata.create_all(current_app.extensions["suntouch_engine"])
    # Пустая адресная книга после удаления последнего контакта — нормальное состояние.
    with conn:
        # Поддержка книг, созданных до появления защиты от параллельных правок.
        if "revision" not in {row["name"] for row in conn.execute("PRAGMA table_info(contacts)")}:
            conn.execute("ALTER TABLE contacts ADD COLUMN revision INTEGER NOT NULL DEFAULT 1")
        first_run = conn.execute("INSERT OR IGNORE INTO profile VALUES (1, ?)", ("Инсаф",)).rowcount
        if first_run and current_app.config["DEMO"]:
            populate(conn)

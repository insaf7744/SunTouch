"""Создание ORM-подключения на приложение, с включёнными SQLite foreign keys."""

from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool


def configure_orm(app, database: Path):
    engine = create_engine(
        URL.create("sqlite+pysqlite", database=str(database)),
        connect_args={"check_same_thread": False, "timeout": 30},
        poolclass=NullPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    app.extensions["suntouch_engine"] = engine
    app.extensions["suntouch_sessions"] = sessionmaker(engine, expire_on_commit=False)

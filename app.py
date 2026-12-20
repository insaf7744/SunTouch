"""Точка входа SunTouch. Запуск из каталога проекта: python app.py"""

import os
import secrets
from hashlib import sha256
from datetime import date
from pathlib import Path

from flask import Flask, abort, request, session

import logic
from contacts import ContactService
from contact_api import api
from db import close_db, db, initialize
from orm import configure_orm
from views import pages
from repository import SqlAlchemyContactRepository


def session_key(directory):
    """Формы из открытых вкладок остаются действительными после перезапуска."""
    key_file = directory / ".session-key"
    try:
        with key_file.open("x", encoding="ascii") as f:
            key_file.chmod(0o600)
            f.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    return key_file.read_text(encoding="ascii")


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=os.getenv("SUNTOUCH_DB") or str(Path(app.instance_path) / "suntouch.db"),
        DEMO=os.getenv("SUNTOUCH_DEMO", "1") != "0",
        EXPLAIN_GRAPH=os.getenv("SUNTOUCH_EXPLAIN") == "1",
        SECRET_KEY=os.getenv("SUNTOUCH_KEY"),
        MAX_CONTENT_LENGTH=6 * 1024 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    if config:
        app.config.update(config)
    database = Path(app.config["DATABASE"]).resolve()
    database.parent.mkdir(parents=True, exist_ok=True)
    configure_orm(app, database)
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = session_key(database.parent)
    # Cookie относится к хосту, а две книги могут работать на разных портах.
    book = sha256(str(database).encode()).hexdigest()[:16]
    app.config["SESSION_COOKIE_NAME"] = "suntouch_" + book
    app.teardown_appcontext(close_db)
    with app.app_context():
        initialize()
    app.extensions["contact_service"] = ContactService(
        SqlAlchemyContactRepository(app.extensions["suntouch_sessions"])
    )

    @app.before_request
    def check_form():
        if request.view_args and any(
            isinstance(v, int) and v > 2**63 - 1 for v in request.view_args.values()
        ):
            abort(404)
        if request.method == "POST" and not request.path.startswith("/api/"):
            token = session.get("csrf")
            if not token or request.form.get("csrf") != token:
                abort(400, "Сеанс формы истёк. Обновите страницу и повторите действие.")

    @app.context_processor
    def shared():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        today = date.today()
        weekday = "Понедельник Вторник Среда Четверг Пятница Суббота Воскресенье".split()
        return dict(
            csrf=session["csrf"],
            book=book,
            undo=session.pop("undo", None),
            today=today.isoformat(),
            weekday=weekday[today.weekday()],
            owner=db().execute("SELECT name FROM profile").fetchone()["name"],
            circles=logic.CIRCLES,
            kinds=logic.KINDS,
            labels=logic.LABELS,
            plural=logic.plural,
        )

    app.add_template_filter(logic.date_label, "date_label")
    app.register_blueprint(pages)
    app.register_blueprint(api)
    return app


if __name__ == "__main__":
    from werkzeug.serving import make_server
    import socket
    import webbrowser

    app = create_app()
    port = int(os.getenv("PORT", "5055"))
    host = "127.0.0.1"
    if port and os.getenv("SUNTOUCH_OPEN") == "1":
        with socket.socket() as probe:
            try:
                probe.bind((host, port))
            except OSError:
                port = 0  # Занятый порт не повод открывать посторонний сайт.
    server = make_server(host, port, app, threaded=True)
    url = f"http://{host}:{server.server_port}/"
    print(f"Откройте {url}", flush=True)
    if os.getenv("SUNTOUCH_OPEN") == "1":
        webbrowser.open(url)
    try:
        server.serve_forever()
    finally:
        server.server_close()

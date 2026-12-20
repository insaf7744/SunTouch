"""Страницы и обработчики HTML-форм. После успешного POST браузер делает GET."""

from datetime import date, timedelta

from flask import (
    Response,
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from contacts import ContactConflictError, ContactDraftBuilder, ContactValidationError
from db import db
from photos import thumbnail
from graph import LEVELS_SQL, MAP_SQL, load_map, read_graph
from logic import matches, KINDS, LABELS, valid_day

pages = Blueprint("pages", __name__)


def go(page, **params):
    return redirect(url_for("pages." + page, **params), code=303)


def person(cid):
    if cid is None or cid > 2**63 - 1:
        abort(404)
    row = current_app.extensions["contact_service"].get(cid)
    if row is None:
        abort(404)
    return row


def filters():
    return {key: request.args[key] for key in ("q", "circle") if request.args.get(key)}


def people():
    rows = db().execute(
        """SELECT c.*,
        (SELECT max(day) FROM interactions WHERE contact_id=c.id) AS last_day
        FROM contacts c"""
    )
    return sorted(rows, key=lambda row: row["name"].casefold())


def contact_choices():
    rows = db().execute("SELECT id, name, phone FROM contacts")
    return sorted(rows, key=lambda row: row["name"].casefold())


def tasks(done=False):
    return (
        db()
        .execute(
            """SELECT r.*, c.name, c.photo FROM reminders r
        JOIN contacts c ON r.contact_id=c.id WHERE r.done=? ORDER BY r.due,r.id""",
            (done,),
        )
        .fetchall()
    )


@pages.get("/")
def home():
    today = date.today().isoformat()
    recent = db().execute(
        """SELECT i.*, c.name,c.photo FROM interactions i
        JOIN contacts c ON c.id=i.contact_id ORDER BY day DESC,i.id DESC LIMIT 5"""
    )
    return render_template(
        "home.html",
        active="home",
        graph=load_map(db())[0],
        recent=recent.fetchall(),
        favorites=[p for p in people() if p["favorite"]],
        due=[t for t in tasks() if t["due"] <= today],
    )


@pages.post("/profile")
def profile():
    name = request.form.get("name", "").strip()
    if not 1 <= len(name) <= 32:
        abort(400, "Введите имя до 32 символов.")
    with db() as conn:
        conn.execute("UPDATE profile SET name=? WHERE id=1", (name,))
    flash("Имя сохранено")
    return go("home")


@pages.get("/photos/<int:cid>")
def photo(cid):
    row = db().execute("SELECT jpeg FROM photos WHERE contact_id=?", (cid,)).fetchone()
    if not row:
        abort(404)
    return Response(row["jpeg"], mimetype="image/jpeg", headers={"Cache-Control": "no-store"})


@pages.get("/contacts")
def contacts():
    query = request.args.get("q", "").strip()
    group = request.args.get("circle", "")
    rows = people()
    total = len(rows)
    if group == "Избранные":
        rows = [p for p in rows if p["favorite"]]
    elif group == "Давно не общались":
        cutoff = (date.today() - timedelta(days=30)).isoformat()
        rows = [p for p in rows if not p["last_day"] or p["last_day"] <= cutoff]
        rows.sort(key=lambda p: p["last_day"] or "")
    elif group:
        rows = [p for p in rows if p["circle"] == group]
    if query:
        rows = [p for p in rows if matches(p, query)]
    return render_template(
        "contacts.html",
        active="contacts",
        rows=rows,
        total=total,
        query=query,
        group=group,
        filters=filters(),
    )


@pages.route("/contacts/new", methods=["GET", "POST"])
@pages.route("/contacts/<int:cid>/edit", methods=["GET", "POST"])
def edit(cid=None):
    data = dict(person(cid)) if cid is not None else {"circle": "Другое"}
    errors = {}
    if request.method == "POST":
        data = (
            ContactDraftBuilder()
            .from_mapping(request.form)
            .favorite("favorite" in request.form)
            .identity(cid, data.get("revision"))
            .build()
        )
        errors = {}
        photo_bytes = None
        upload = request.files.get("photo")
        if upload:
            try:
                upload.stream.seek(0, 2)
                if upload.stream.tell() > 5 * 1024 * 1024:
                    raise ValueError("Выберите фотографию до 5 МБ.")
                upload.stream.seek(0)
                photo_bytes = thumbnail(upload.stream)
            except ValueError as exc:
                errors["photo"] = str(exc)
        if cid is not None and request.form.get("revision") != str(data["revision"]):
            errors["conflict"] = "Карточка изменилась в другой вкладке. Ваши правки не записаны."
        if not errors:
            try:
                saved = current_app.extensions["contact_service"].save(
                    data, photo_bytes, "remove_photo" in request.form
                )
                flash("Контакт добавлен" if cid is None else "Изменения сохранены")
                return go("detail", cid=saved, **filters())
            except ContactValidationError as exc:
                errors.update(exc.errors)
            except ContactConflictError as exc:
                errors["conflict"] = str(exc)
        if photo_bytes:
            errors["photo"] = "После исправления полей выберите фотографию ещё раз."
    status = 409 if "conflict" in errors else (422 if errors else 200)
    existing = db().execute("SELECT id,name,phone,email FROM contacts WHERE id!=?", (cid or 0,))
    return (
        render_template(
            "form.html",
            active="contacts",
            p=data,
            errors=errors,
            existing=list(map(dict, existing)),
            filters=filters(),
        ),
        status,
    )


@pages.get("/contacts/<int:cid>")
def detail(cid):
    p = person(cid)
    # Существующие связи и варианты для формы получаем одной выборкой.
    candidates = db().execute(
        """SELECT c.id, c.name, c.phone, c.photo, l.label
           FROM contacts AS c
           LEFT JOIN links AS l
             ON l.a = min(c.id, :cid) AND l.b = max(c.id, :cid)
           WHERE c.id <> :cid""",
        {"cid": cid},
    )
    links, others = [], []
    for row in sorted(candidates, key=lambda c: c["name"].casefold()):
        if row["label"] is None:
            others.append(row)
        else:
            links.append(row)
    history = (
        db()
        .execute(
            """SELECT * FROM interactions WHERE contact_id=?
        ORDER BY day DESC,id DESC""",
            (cid,),
        )
        .fetchall()
    )
    pending = (
        db()
        .execute(
            """SELECT * FROM reminders WHERE contact_id=? AND done=0
        ORDER BY due,id""",
            (cid,),
        )
        .fetchall()
    )
    return render_template(
        "detail.html",
        active="contacts",
        p=p,
        filters=filters(),
        history=history,
        links=links,
        pending=pending,
        others=others,
    )


@pages.post("/contacts/<int:cid>/delete")
def delete(cid):
    p = person(cid)
    deleted_name = current_app.extensions["contact_service"].delete(cid)
    if deleted_name is None:
        abort(404)
    flash(f'Контакт «{deleted_name or p["name"]}» удалён')
    return go("contacts", **filters())


@pages.post("/contacts/<int:cid>/favorite")
def favorite(cid):
    person(cid)
    with db() as conn:
        conn.execute(
            "UPDATE contacts SET favorite=1-favorite, revision=revision+1 WHERE id=?", (cid,)
        )
    return go("detail", cid=cid, **filters())


@pages.post("/contacts/<int:cid>/history")
def log_meeting(cid):
    person(cid)
    day = request.form.get("day", "")
    kind = request.form.get("kind")
    note = request.form.get("note", "").strip().replace("\r\n", "\n")
    if not valid_day(day) or day > date.today().isoformat() or kind not in KINDS or len(note) > 500:
        abort(400, "Проверьте тип общения, длину записи и дату. Встреча уже должна состояться.")
    with db() as conn:
        result = conn.execute(
            "INSERT INTO interactions(contact_id,day,kind,note) VALUES (?,?,?,?)",
            (cid, day, kind, note),
        )
    flash("Запись добавлена в историю")
    return go("detail", cid=cid, _anchor=f"event-{result.lastrowid}", **filters())


@pages.post("/history/<int:item>/delete")
def delete_entry(item):
    row = db().execute("SELECT contact_id FROM interactions WHERE id=?", (item,)).fetchone()
    if not row:
        abort(404)
    with db() as conn:
        conn.execute("DELETE FROM interactions WHERE id=?", (item,))
    return go("detail", cid=row["contact_id"], _anchor="history", **filters())


@pages.post("/contacts/<int:cid>/links")
def add_link(cid):
    other = request.form.get("other", type=int)
    label = request.form.get("label")
    if not other or other == cid or label not in LABELS:
        abort(400, "Выберите двух разных людей и тип связи.")
    person(cid)
    person(other)
    a, b = sorted((cid, other))
    with db() as conn:
        result = conn.execute(
            "INSERT INTO links VALUES (?,?,?) ON CONFLICT(a,b) DO NOTHING", (a, b, label)
        )
    flash("Связь добавлена" if result.rowcount else "Такая пара уже связана")
    if request.form.get("source") == "graph":
        return go("graph", focus=cid, end=other)
    return go("detail", cid=cid, _anchor="links", **filters())


@pages.post("/contacts/<int:cid>/links/<int:other>/delete")
def remove_link(cid, other):
    person(cid)
    with db() as conn:
        conn.execute("DELETE FROM links WHERE a=? AND b=?", sorted((cid, other)))
    flash("Связь удалена")
    if request.form.get("source") == "graph":
        return go("graph", focus=cid, end=other)
    return go("detail", cid=cid, _anchor="links", **filters())


@pages.get("/graph")
def graph():
    start = request.args.get("focus", type=int)
    target = request.args.get("end", type=int)
    explain = current_app.config["EXPLAIN_GRAPH"] or request.args.get("explain") == "1"
    trace = [] if explain else None
    data, by_id, focus, end, path = read_graph(db(), start, target, trace)
    if ("focus" in request.args and start not in by_id) or (
        "end" in request.args and target not in by_id
    ):
        flash("Контакт не найден. Выберите участников заново.")
        return go("graph")
    return render_graph(data, by_id, focus, end, path, trace)


def render_graph(data, by_id, focus, end, path, trace=None):
    rows = by_id.values()
    types = {(e["a"], e["b"]): e["label"] for e in data["edges"]}
    steps = [types[tuple(sorted(pair))] for pair in zip(path, path[1:])]
    neighbors = {}
    for link in data["edges"]:
        a, b = link["a"], link["b"]
        if focus in (a, b):
            neighbors[b if a == focus else a] = link["label"]
    others = [p for p in rows if p["id"] != focus and p["id"] not in neighbors]
    return render_template(
        "graph.html",
        active="graph",
        graph=data,
        trace=trace,
        map_sql=MAP_SQL,
        levels_sql=LEVELS_SQL,
        focus=focus,
        end=end,
        path=path,
        steps=steps,
        neighbors=neighbors,
        contacts=by_id,
        others=others,
    )


@pages.get("/reminders")
def reminders():
    done = request.args.get("status") == "done"
    rows = tasks(done)
    return render_template(
        "reminders.html",
        active="reminders",
        rows=rows[::-1] if done else rows,
        done=done,
        choices=contact_choices(),
    )


@pages.post("/reminders")
def new_reminder():
    cid = request.form.get("contact_id", type=int)
    person(cid)
    task = request.form.get("task", "").strip()
    due = request.form.get("due", "")
    if not valid_day(due) or not 1 <= len(task) <= 120:
        abort(400, "Укажите дату и текст длиной до 120 символов.")
    with db() as conn:
        result = conn.execute(
            "INSERT INTO reminders(contact_id,due,task) VALUES (?,?,?)", (cid, due, task)
        )
    flash("Напоминание создано")
    if request.form.get("source") == "detail":
        return go("detail", cid=cid, _anchor=f"task-{result.lastrowid}", **filters())
    return go("reminders", _anchor=f"task-{result.lastrowid}")


@pages.post("/reminders/<int:rid>/edit")
def edit_reminder(rid):
    task = request.form.get("task", "").strip()
    due = request.form.get("due", "")
    if not valid_day(due) or not 1 <= len(task) <= 120:
        abort(400, "Укажите дату и текст длиной до 120 символов.")
    with db() as conn:
        updated = conn.execute(
            "UPDATE reminders SET task=?,due=? WHERE id=? AND done=0", (task, due, rid)
        ).rowcount
    flash("Планы обновлены" if updated else "Задача уже выполнена или удалена")
    return go("reminders", _anchor=f"task-{rid}")


@pages.post("/reminders/<int:rid>/<action>")
def change_reminder(rid, action):
    row = db().execute("SELECT * FROM reminders WHERE id=?", (rid,)).fetchone()
    if not row or action not in ("delete", "done", "restore"):
        abort(404)
    with db() as conn:
        if action == "delete":
            conn.execute("DELETE FROM reminders WHERE id=?", (rid,))
        else:
            conn.execute("UPDATE reminders SET done=? WHERE id=?", (action == "done", rid))
    flash(
        {"done": "Выполнено", "restore": "Возвращено в планы", "delete": "Напоминание удалено"}[
            action
        ]
    )
    source = request.form.get("source")
    if action == "done":
        session["undo"] = (rid, source)
    if source == "detail":
        return go("detail", cid=row["contact_id"], _anchor="plans", **filters())
    if source == "home":
        return go("home")
    return go("reminders", status="done" if row["done"] and action == "delete" else None)


@pages.app_errorhandler(405)
@pages.app_errorhandler(400)
@pages.app_errorhandler(404)
@pages.app_errorhandler(413)
def problem(error):
    if request.path.startswith("/api/"):
        return jsonify({"error": {
            "code": f"HTTP_{error.code}", "message": error.description, "fields": []
        }}), error.code
    return render_template("error.html", error=error), error.code

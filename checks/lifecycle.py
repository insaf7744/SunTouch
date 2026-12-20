"""Детерминированный прогон жизненного цикла адресной книги без реальных данных."""

import random
import sqlite3
import tempfile
import sys
import re
import json
from pathlib import Path
from contextlib import closing
from datetime import date, timedelta

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app

rng = random.Random(3106)
people = {}
links = {}
hist = {}
tasks = {}
stats = {}


def operation(cmd):
    if cmd == "new":
        name = (
            rng.choice(
                [
                    "Илья Ветров",
                    "Аня",
                    "Артём",
                    "Евгений",
                    "Ярослав",
                    "Алиса",
                    "Татьяна",
                    "Ольга",
                    "Виктор",
                    "Ким",
                    "Иван",
                    "Саша",
                    "Крис",
                    "Юля",
                ]
            )
            + " "
            + str(i)
        )
        data = dict(
            name=name, email=f"mail{i}@example.org", phone=f"8911333{i:04}", circle="Друзья"
        )
        response = post("/contacts/new", **data)
        ident = int(response.location.rsplit("/", 1)[1])
        people[ident] = data
        return
    a = rng.choice(sorted(people))
    route = f"/contacts/{a}"
    if cmd == "delete":
        post(route + "/delete")
        del people[a]
        for pair in list(links):
            if a in pair:
                del links[pair]
        for mapping in (tasks, hist):
            for key, info in list(mapping.items()):
                if info[0] == a:
                    del mapping[key]
    if cmd == "edit":
        people[a]["phone"] = f"8911444{i:04}"
        post(route + "/edit", **people[a])
    if cmd == "link":
        b = rng.choice(sorted(set(people) - {a}))
        pair = tuple(sorted((a, b)))
        if pair not in links:
            label = rng.choice(["Друзья", "Коллеги"])
            post(route + "/links", other=b, label=label)
            links[pair] = label
    if cmd == "unlink":
        a, b = rng.choice(sorted(links))
        del links[(a, b)]
        if rng.randrange(2):
            a, b = b, a
        post(f"/contacts/{a}/links/{b}/delete")
    if cmd == "record":
        day = str(date.today() - timedelta(days=rng.randrange(120)))
        note = f"Запись {i}"
        post(route + "/history", day=day, kind="Звонок", note=note)
        pk = conn.execute("SELECT max(id) FROM interactions").fetchone()[0]
        hist[pk] = (a, day, note)
    if cmd == "erase":
        pk = rng.choice(sorted(hist))
        post(f"/history/{pk}/delete")
        del hist[pk]
    if cmd == "task":
        day = str(date.today() + timedelta(days=rng.randrange(-15, 30)))
        task = f"Напоминание {i}"
        post("/reminders", contact_id=a, task=task, due=day)
        pk = conn.execute("SELECT max(id) FROM reminders").fetchone()[0]
        tasks[pk] = (a, day, task, 0)
    if cmd == "change_task":
        pk = rng.choice(sorted(tasks))
        a, day, task, done = tasks[pk]
        mode = rng.choice(["delete", "restore" if done else "done"])
        post(f"/reminders/{pk}/{mode}")
        if mode == "delete":
            del tasks[pk]
        else:
            tasks[pk] = (a, day, task, 1 - done)
    if cmd == "path":
        b = rng.choice(sorted(set(people) - {a}))
        data = c.get("/graph", query_string={"focus": a, "end": b})
        assert data.status_code == 200
        code = re.search('<script[^>]+id="network"[^>]*>(.*?)</script>', data.text, re.S).group(1)
        path = json.loads(code)["path"]
        # Минимальное число рёбер считаем повторной релаксацией расстояний.
        d = {v: (0 if v == a else float("inf")) for v in people}
        for _ in range(len(people) - 1):
            for x, y in links:
                d[x] = min(d[x], 1 + d[y])
                d[y] = min(d[y], 1 + d[x])
        if path:
            assert len(path) == 1 + d[b] and path[0] == a and path[-1] == b
            assert all(tuple(sorted((x, y))) in links for x, y in zip(path, path[1:]))
        else:
            assert d[b] == float("inf")


def verify():
    assert not conn.execute("PRAGMA foreign_key_check").fetchall()
    assert dict(conn.execute("SELECT id,phone FROM contacts")) == {
        i: p["phone"] for i, p in people.items()
    }
    assert {(a, b): k for a, b, k in conn.execute("SELECT a,b,label FROM links")} == links
    assert {
        k: (a, day, note)
        for k, a, day, note in conn.execute("SELECT id,contact_id,day,note FROM interactions")
    } == hist
    assert {
        k: (a, d, t, z)
        for k, a, d, t, z in conn.execute("SELECT id,contact_id,due,task,done FROM reminders")
    } == tasks


def post(route, **data):
    if route.endswith("/edit"):
        cid = int(route.split("/")[2])
        if "revision" in {x[1] for x in conn.execute("PRAGMA table_info(contacts)")}:
            data["revision"] = conn.execute(
                "SELECT revision FROM contacts WHERE id=?", (cid,)
            ).fetchone()[0]
    result = c.post(route, data={"csrf": token, **data})
    assert result.status_code == 303, (route, result.status_code)
    return result


with tempfile.TemporaryDirectory() as d:
    cfg = {"TESTING": True, "DATABASE": str(Path(d) / "state.db"), "DEMO": False}
    with closing(sqlite3.connect(cfg["DATABASE"])) as conn:
        for i in range(600):
            if i % 100 == 0:
                c = create_app(cfg).test_client()
                c.get("/")
                with c.session_transaction() as session:
                    token = session["csrf"]
                verify()
            commands = ["new"] * 2
            if people:
                commands += ["delete", "edit", "record", "task"]
            if len(people) > 1:
                commands += ["link"] * 3 + ["path"] * 3
            if links:
                commands.append("unlink")
            if hist:
                commands.append("erase")
            if tasks:
                commands.append("change_task")
            if len(people) > 30:
                commands += ["delete"] * 2
            cmd = rng.choice(commands)
            operation(cmd)
            stats[cmd] = stats.get(cmd, 0) + 1
            verify()
            if i % 40 == 0:
                for route in ["/", "/contacts", "/graph", "/reminders", "/reminders?status=done"]:
                    assert c.get(route).status_code == 200
        print(stats)
        print(conn.execute("PRAGMA integrity_check").fetchall())

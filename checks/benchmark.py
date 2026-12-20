"""Сравнение на временных SQLite-файлах. Запуск из корня проекта."""

import platform
import sqlite3
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from db import db
from graph import read_graph, shortest_path_cte
from logic import shortest_path
from views import people, render_graph

REPEATS = 101


def before(conn, start, end):
    # Две прежние выборки network() и третий запрос people() с MAX(day).
    nodes = conn.execute("SELECT id,name,photo FROM contacts ORDER BY id")
    edges = conn.execute("SELECT a,b,label FROM links ORDER BY a,b")
    data = dict(nodes=list(map(dict, nodes)), edges=list(map(dict, edges)))
    contacts = {p["id"]: p for p in people()}
    path = shortest_path(data["edges"], start, end) if end else []
    return data, contacts, path


def after(conn, start, end):
    data, contacts, _, _, path = read_graph(conn, start, end)
    return data, contacts, path


def timings(old, new):
    # Чередуем порядок, 10 прогревочных пар перед измерением.
    samples = [[], []]
    for i in range(-10, REPEATS):
        for k in ((0, 1) if i % 2 == 0 else (1, 0)):
            fn = (old, new)[k]
            t = perf_counter_ns()
            fn()
            elapsed = (perf_counter_ns() - t) / 1e6
            if i >= 0:
                samples[k].append(elapsed)
    return [median(group) for group in samples]


def counted(conn, fn):
    statements = []
    conn.set_trace_callback(statements.append)
    try:
        result = fn()
    finally:
        conn.set_trace_callback(None)
    reads = sum(sql.lstrip().upper().startswith(("SELECT", "WITH")) for sql in statements)
    return result, reads, len(statements)


def compare(app, start, end):
    conn = db()
    old = lambda: before(conn, start, end)
    new = lambda: after(conn, start, end)
    (data, rows, path), ro, total_o = counted(conn, old)
    (graph, contacts, route), rn, total_n = counted(conn, new)
    assert graph == data and route == path and list(rows) == list(contacts)
    assert all(value == rows[i][k] for i, row in contacts.items() for k, value in row.items())
    print(f"\nV={len(rows)}, E={len(data['edges'])}, {start} → {end or 'без цели'}")
    assert (ro, rn) == (3, 2 if end else 1)
    print(f"Чтений {ro} → {rn}, всех команд с BEGIN и COMMIT {total_o} → {total_n}")
    if end:
        edges = data["edges"]
        print("Путь, мс      %.4f → %.4f" % tuple(timings(
            lambda: shortest_path(edges, start, end),
            lambda: shortest_path_cte(conn, start, end, len(rows))
        )))
    print("Данные, мс    %.4f → %.4f" % tuple(timings(old, new)))

    # Один и тот же шаблон и стек Flask. Внешний app_context сохраняет соединение.
    client = app.test_client()
    url = f"/graph?focus={start}" + (f"&end={end}" if end else "")
    current = app.view_functions["pages.graph"]

    def previous():
        g, people_by_id, chain = old()
        return render_graph(g, people_by_id, start, end, chain)

    def page(handler):
        app.view_functions["pages.graph"] = handler
        response = client.get(url)
        assert response.status_code == 200
        return response.data

    try:
        html_old, co, _ = counted(conn, lambda: page(previous))
        html_new, cn, _ = counted(conn, lambda: page(current))
        assert html_old == html_new and (co, cn) == (ro + 1, rn + 1)
        print(f"Чтений с шапкой {co} → {cn}")
        print("Flask, мс     %.4f → %.4f" % tuple(timings(lambda: page(previous), lambda: page(current))))
    finally:
        app.view_functions["pages.graph"] = current


def run():
    print(platform.system(), platform.machine(), "Python", platform.python_version(),
          "SQLite", sqlite3.sqlite_version, "медиана", REPEATS)
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(dict(DATABASE=tmp + "/demo.db", TESTING=True, EXPLAIN_GRAPH=False, DEMO=True))
        with app.app_context():
            compare(app, 5, None)
            compare(app, 5, 12)
            compare(app, 5, 2)
        app = create_app(dict(DATABASE=tmp + "/line.db", TESTING=True, EXPLAIN_GRAPH=False, DEMO=False))
        with app.app_context():
            with db() as conn:
                conn.executemany("INSERT INTO contacts(id,name,phone,email,circle) VALUES (?,?,'','','')",
                                 [(i, f"Контакт {i}") for i in range(1, 101)])
                conn.executemany("INSERT INTO links VALUES (?,?,'Друзья')",
                                 [(i, i + 1) for i in range(1, 100)])
            compare(app, 1, 100)


if __name__ == "__main__":
    run()

"""Проверка BFS по независимому эталону Флойда-Уоршелла и HTTP-переходов."""

import itertools, json, re, sqlite3, sys, tempfile
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from logic import shortest_path
from graph import load_map, shortest_path_cte
from app import create_app
from db import db


def floyd(ids, edges):
    dist = {i: {j: 0 if i == j else float("inf") for j in ids} for i in ids}
    for p in edges:
        dist[p["a"]][p["b"]] = dist[p["b"]][p["a"]] = 1
    for via in ids:
        for i, j in itertools.product(ids, repeat=2):
            dist[i][j] = min(dist[i][j], dist[i][via] + dist[via][j])
    return dist


def check(ids, edges, probe):
    dist = floyd(ids, edges)
    for i, j in itertools.product(ids, repeat=2):
        path = probe(i, j)
        if dist[i][j] == float("inf"):
            assert path == [], (i, j, path)
        else:
            assert path[0] == i and path[-1] == j and len(path) == dist[i][j] + 1, (
                i,
                j,
                path,
                dist[i][j],
            )
            assert all(dist[a][b] == 1 for a, b in zip(path, path[1:])), path


def exhaustive():
    ids = [2, 18, 42, 110, 299]
    edges = [dict(a=a, b=b) for a, b in itertools.combinations(ids, 2)]
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript((Path(__file__).resolve().parents[1] / "schema.sql").read_text())
        conn.executemany("INSERT INTO contacts(id,name,phone,email,circle) VALUES (?, 'A','','','')",
                         [(i,) for i in ids])
        for mask in range(1 << len(edges)):
            enabled = [edge for k, edge in enumerate(edges) if mask & (1 << k)]
            conn.execute("DELETE FROM links")
            conn.executemany("INSERT INTO links VALUES (:a,:b,'Друзья')", enabled)
            data, people = load_map(conn)
            assert set(people) == set(ids)
            assert [n["id"] for n in data["nodes"]] == ids
            assert [(e["a"], e["b"]) for e in data["edges"]] == [
                (e["a"], e["b"]) for e in enabled
            ]
            check(ids, enabled, lambda i, j: shortest_path(enabled, i, j))
            check(ids, enabled, lambda i, j: shortest_path_cte(conn, i, j, len(ids)))
    print("CTE и BFS: 25 600 путей по 1 024 неориентированным графам из 5 вершин с пропусками в ID — OK")


def e2e(tempdir):
    app = create_app({"DATABASE": tempdir + "/test.db", "DEMO": True, "TESTING": True})
    client = app.test_client()
    client.get("/graph")
    with client.session_transaction() as s:
        token = s["csrf"]

    def route(i, j):
        if i == j:
            return [i]
        response = client.get("/graph", query_string={"focus": i, "end": j})
        assert response.status_code == 200
        data = json.loads(
            re.search(
                r'<script[^>]+id="network"[^>]*>(.*?)</script>', response.text, re.DOTALL
            ).group(1)
        )
        assert data["focus"] == i
        return data["path"]

    def inspect():
        with app.app_context():
            ids = [p[0] for p in db().execute("SELECT id FROM contacts")]
            edges = list(db().execute("SELECT a,b FROM links"))
        check(ids, edges, route)
        print(f"HTTP: {len(ids)} вершин, {len(edges)} рёбер, {len(ids)*(len(ids)-1)} пар — OK")

    inspect()
    old = route(5, 12)
    assert old == [5, 2, 1, 3, 12]

    def post(url, **d):
        r = client.post(url, data=dict(csrf=token, **d))
        assert r.status_code == 303

    post("/contacts/5/links", other=12, label="Знакомые", source="graph")
    assert route(5, 12) == [5, 12]
    post("/contacts/12/links", other=5, label="Друзья", source="graph")
    inspect()
    post("/contacts/12/links/5/delete")
    assert route(5, 12) == old
    post("/contacts/1/delete")
    post("/contacts/new", name="Анна", phone="+71111111111", email="a@test.org", circle="Работа")
    inspect()
    assert not route(5, 15)
    print(
        "Добавление прямой связи, подавление дубля, удаление связи с обратной стороны, восстановление цепочки, удаление центрального узла, добавление изолированного — OK"
    )


if __name__ == "__main__":
    exhaustive()
    with tempfile.TemporaryDirectory() as tmp:
        e2e(tmp)

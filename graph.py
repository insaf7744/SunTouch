"""Построение карты и поиск пути в неориентированном графе знакомств."""

from pathlib import Path

SQL = Path(__file__).with_name("sql")
MAP_SQL = (SQL / "map.sql").read_text(encoding="utf-8")
LEVELS_SQL = (SQL / "levels.sql").read_text(encoding="utf-8")


def load_map(conn):
    """Одно чтение для выпадающих списков, портретов и линий."""
    contacts = {}
    nodes, edges = [], []
    for cid, name, phone, photo, other, label in conn.execute(MAP_SQL):
        if cid not in contacts:
            node = dict(id=cid, name=name, photo=photo)
            nodes.append(node)
            contacts[cid] = dict(node, phone=phone)
        if other is not None:
            edges.append(dict(a=cid, b=other, label=label))
    ordered = sorted(contacts.values(), key=lambda c: c["name"].casefold())
    return dict(nodes=nodes, edges=edges), {c["id"]: c for c in ordered}


def shortest_path_cte(conn, start, end, size, trace=None):
    """SQLite выдаёт шаги по слоям. Первое появление вершины даёт кратчайший путь."""
    parent = {}
    last_new = -1
    # В кратчайшей цепочке нет повторов, поэтому в ней максимум V - 1 рёбер.
    cursor = conn.execute(LEVELS_SQL, {"start": start, "max_depth": size - 1})
    try:
        for cid, depth, via in cursor:
            # Если целый слой не дал новых вершин, дальше их тоже не будет.
            if depth > last_new + 1:
                break
            if cid in parent:
                continue
            parent[cid] = via
            if trace is not None:
                trace.append((depth, cid, via))
            last_new = depth
            if cid == end:
                path = []
                while cid is not None:
                    path.append(cid)
                    cid = parent[cid]
                return path[::-1]
        return []
    finally:
        cursor.close()


def read_graph(conn, focus, end, trace=None):
    """Обе выборки должны описывать одну и ту же версию связей."""
    with conn:
        if end is not None:
            conn.execute("BEGIN")
        data, people = load_map(conn)
        if focus is None and people:
            focus = data["nodes"][0]["id"]
        if end == focus:
            end = None
        path = []
        if focus in people and end in people:
            path = shortest_path_cte(conn, focus, end, len(people), trace)
    return data, people, focus, end, path

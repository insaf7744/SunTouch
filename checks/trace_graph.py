"""Печать реальных чтений Flask и SQLAlchemy только на временной демобазе."""

import sys
import tempfile
from pathlib import Path

from sqlalchemy import event

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from db import db
from graph import LEVELS_SQL, read_graph


def run():
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(dict(DATABASE=tmp + "/demo.db", TESTING=True, DEMO=True))
        statements = []

        @event.listens_for(app.extensions["suntouch_engine"], "connect")
        def watch_orm(connection, record):
            connection.set_trace_callback(statements.append)

        client = app.test_client()
        with app.app_context():
            conn = db()
            conn.set_trace_callback(statements.append)
            for url in ("/contacts", "/contacts/5", "/graph?focus=5", "/graph?focus=5&end=12"):
                statements.clear()
                response = client.get(url)
                assert response.status_code == 200
                reads = [q for q in statements if q.lstrip().upper().startswith(("SELECT", "WITH"))]
                print(f"\nGET {url} · чтений {len(reads)}")
                for i, sql in enumerate(reads, 1):
                    sql = "\n".join(line.rstrip() for line in sql.strip().splitlines())
                    print(f"\n[{i}] {sql}")
            conn.set_trace_callback(None)
            trace = []
            _, people, _, _, path = read_graph(conn, 5, 12, trace)
            print("\nСлой | id | откуда | имя")
            for depth, cid, via in trace:
                print(depth, cid, via, people[cid]["name"], sep="  |  ")
            print("Путь", " → ".join(map(str, path)))
            print("\nПлан SQLite для рекурсивного обхода")
            for row in conn.execute("EXPLAIN QUERY PLAN " + LEVELS_SQL,
                                    dict(start=5, max_depth=len(people)-1)):
                print(row["detail"])


if __name__ == "__main__":
    run()

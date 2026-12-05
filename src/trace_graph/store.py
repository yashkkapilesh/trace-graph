"""SQLite persistence (stdlib ``sqlite3``). One file holds the whole graph.

Schema (``PRAGMA user_version = 1``)::

    nodes(id PRIMARY KEY, kind, title, text, source, url, attrs JSON)
    edges(src, dst, method, confidence, evidence, PRIMARY KEY(src, dst))
    sources(path PRIMARY KEY, parser, nodes)
    dangling(node_id, target, kind, explicit, location)
    meta(key PRIMARY KEY, value)

Query it directly if you like: ``sqlite3 .trace-graph.db "select * from edges"``.
"""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from pathlib import Path

from .models import Edge, Graph, Node, RawRef, SourceFile

SCHEMA_VERSION = 1
DEFAULT_DB = ".trace-graph.db"

_SCHEMA = """
CREATE TABLE nodes(id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT, text TEXT,
                   source TEXT, url TEXT, attrs TEXT);
CREATE TABLE edges(src TEXT NOT NULL, dst TEXT NOT NULL, method TEXT NOT NULL,
                   confidence REAL NOT NULL, evidence TEXT, PRIMARY KEY(src, dst));
CREATE TABLE sources(path TEXT PRIMARY KEY, parser TEXT, nodes INTEGER);
CREATE TABLE dangling(node_id TEXT, target TEXT, kind TEXT, explicit INTEGER, location TEXT);
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX edges_dst ON edges(dst);
CREATE INDEX nodes_kind ON nodes(kind);
"""


class StoreError(RuntimeError):
    pass


def save(graph: Graph, path: str | Path) -> Path:
    """Write the graph to ``path`` atomically (a temp file, then rename)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".trace-graph-", suffix=".db", dir=target.parent)
    os.close(fd)
    try:
        con = sqlite3.connect(tmp)
        try:
            con.executescript(_SCHEMA)
            con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            con.executemany("INSERT INTO nodes VALUES (?,?,?,?,?,?,?)", [
                (n.id, n.kind, n.title, n.text, n.source, n.url,
                 json.dumps(n.attrs, sort_keys=True)) for n in graph.nodes.values()])
            con.executemany("INSERT INTO edges VALUES (?,?,?,?,?)", [
                (e.src, e.dst, e.method, e.confidence, e.evidence) for e in graph.edges])
            con.executemany("INSERT INTO sources VALUES (?,?,?)", [
                (s.path, s.parser, s.nodes) for s in graph.sources])
            con.executemany("INSERT INTO dangling VALUES (?,?,?,?,?)", [
                (r.node_id, r.target, r.kind, int(r.explicit), r.where) for r in graph.dangling])
            con.executemany("INSERT INTO meta VALUES (?,?)", sorted(graph.meta.items()))
            con.commit()
        finally:
            con.close()
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return target


def load(path: str | Path) -> Graph:
    p = Path(path)
    if not p.is_file():
        raise StoreError(f"no graph database at {p} (run: trace-graph build ./docs ./exports)")
    con = sqlite3.connect(f"file:{p.resolve().as_posix()}?mode=ro", uri=True)
    try:
        version = con.execute("PRAGMA user_version").fetchone()[0]
        if version != SCHEMA_VERSION:
            raise StoreError(f"{p} is not a trace-graph v{SCHEMA_VERSION} database")
        g = Graph()
        for row in con.execute("SELECT id, kind, title, text, source, url, attrs FROM nodes "
                               "ORDER BY id"):
            g.nodes[row[0]] = Node(row[0], row[1], row[2] or "", row[3] or "", row[4] or "",
                                   row[5] or "", json.loads(row[6] or "{}"))
        g.edges = [Edge(*row) for row in con.execute(
            "SELECT src, dst, method, confidence, evidence FROM edges ORDER BY rowid")]
        g.sources = [SourceFile(*row) for row in con.execute(
            "SELECT path, parser, nodes FROM sources ORDER BY path")]
        g.dangling = [RawRef(r[0], r[1], r[2], bool(r[3]), r[4]) for r in con.execute(
            "SELECT node_id, target, kind, explicit, location FROM dangling ORDER BY rowid")]
        g.meta = dict(con.execute("SELECT key, value FROM meta"))
        return g
    except sqlite3.DatabaseError as exc:
        raise StoreError(f"{p} is not a readable trace-graph database: {exc}") from None
    finally:
        con.close()

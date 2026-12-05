import sqlite3

import pytest

from helpers import WORKSPACE
from trace_graph.engine import analyze, build_graph
from trace_graph.report.jsonout import render_json
from trace_graph.store import StoreError, load, save


def test_round_trip_preserves_the_analysis(tmp_path):
    g = build_graph([WORKSPACE])
    path = save(g, tmp_path / "g.db")
    assert render_json(analyze(load(path))) == render_json(analyze(g))


def test_database_is_plain_sqlite(tmp_path):
    path = save(build_graph([WORKSPACE]), tmp_path / "g.db")
    con = sqlite3.connect(path)
    n = con.execute("select count(*) from edges where method='lexical'").fetchone()[0]
    con.close()
    assert n == 7


def test_missing_and_foreign_databases_raise(tmp_path):
    with pytest.raises(StoreError):
        load(tmp_path / "nope.db")
    bad = tmp_path / "other.db"
    con = sqlite3.connect(bad)
    con.execute("create table t(x)")
    con.commit()
    con.close()
    with pytest.raises(StoreError):
        load(bad)
    junk = tmp_path / "junk.db"
    junk.write_bytes(b"not a database at all" * 50)
    with pytest.raises(StoreError):
        load(junk)

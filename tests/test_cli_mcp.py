import io
import json

import pytest

from helpers import MINI, ROOT, WORKSPACE, example, write
from trace_graph import llm
from trace_graph.cli import demo_path, main
from trace_graph.engine import why
from trace_graph.mcp import handle, serve


def test_demo_runs_without_keys(capsys, monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_HOST"):
        monkeypatch.delenv(k, raising=False)
    assert main(["--demo", "--no-color"]) == 0
    assert "4 of 9 features trace from quote to release" in capsys.readouterr().out


def test_build_then_query_a_database(tmp_path, capsys):
    db = tmp_path / "g.db"
    assert main(["build", str(write(tmp_path / "ws", MINI)), "--db", str(db)]) == 0
    assert main(["why", "invoice csv", "--db", str(db), "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "REQ-1" in out and "6 of 6 stations linked" in out
    assert main(["impact", "FIN-1", "--db", str(db), "-f", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["lines"] == ["REQ-1"]


def test_gates_and_errors(tmp_path, capsys):
    assert main(["report", "--demo", "--fail-under", "90", "-f", "badge"]) == 1
    assert main(["report", "--demo", "--fail-under", "70", "-f", "badge"]) == 0
    assert main(["gaps", "--demo", "--max-gaps", "3", "--no-color"]) == 1
    assert main(["report", "--db", str(tmp_path / "missing.db")]) == 2
    assert main(["report", "--from", str(tmp_path / "nope")]) == 2
    assert main(["report", "--demo", "--min-similarity", "2"]) == 2
    assert main([]) == 2
    capsys.readouterr()


def test_out_dir_writes_every_format(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["report", "--demo", "--out-dir", str(out), "-q"]) == 0
    names = sorted(p.name for p in out.iterdir())
    assert names == ["trace-graph.badge.md", "trace-graph.html", "trace-graph.json",
                     "trace-graph.md", "trace-graph.svg", "trace-graph.txt"]


def test_why_json_and_no_match_exit_code(capsys):
    assert main(["why", "REQ-6", "--demo", "-f", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["lines"][0]["missing"] == ["test"]
    assert main(["why", "zzzz qqqq", "--demo"]) == 1


def test_llm_dry_run_sends_nothing(capsys, monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("network used")
    monkeypatch.setattr(llm, "_http_post", boom)
    assert main(["why", "REQ-2", "--demo", "--llm-dry-run", "--no-color"]) == 0
    err = capsys.readouterr().err
    assert "Line REQ-2:" in err and "Dana L9" in err


def test_llm_needs_a_key(capsys, monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_HOST"):
        monkeypatch.delenv(k, raising=False)
    assert main(["why", "REQ-2", "--demo", "--llm"]) == 2


def test_llm_narrative_with_recorded_transport(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    seen = {}

    def transport(url, headers, body):
        seen.update(url=url, body=body)
        return {"content": [{"type": "text", "text": "Dana asked for CSV export (REQ-2)."}]}

    a = example()
    result = why(a, "REQ-2")
    text = llm.narrate(a, result, "anthropic", transport=transport)
    assert text.startswith("Dana asked")
    assert seen["url"].startswith("https://")
    assert "Every Monday I filter" in seen["body"]["messages"][0]["content"]
    assert result["narrative"].startswith("Model summary (anthropic")


def test_llm_refuses_plain_http_remote():
    with pytest.raises(llm.LLMError):
        llm._check_url("http://example.com/v1")
    llm._check_url("http://localhost:11434/api/chat")


def test_mcp_protocol():
    a = example()
    init = handle(a, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                      "params": {"protocolVersion": "2025-03-26"}})
    assert init["result"]["protocolVersion"] == "2025-03-26"
    tools = handle(a, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
    assert {t["name"] for t in tools} == {"trace_why", "trace_impact", "trace_gaps",
                                          "trace_summary"}
    res = handle(a, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                     "params": {"name": "trace_why", "arguments": {"query": "export button"}}})
    assert res["result"]["structuredContent"]["lines"][0]["id"] == "REQ-2"
    gaps = handle(a, {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                      "params": {"name": "trace_gaps", "arguments": {"kind": "untested"}}})
    assert [g["node"] for g in gaps["result"]["structuredContent"]["gaps"]] == ["REQ-6"]
    assert handle(a, {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    bad = handle(a, {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                     "params": {"name": "rm_rf"}})
    assert bad["error"]["code"] == -32602
    empty = handle(a, {"jsonrpc": "2.0", "id": 6, "method": "tools/call",
                       "params": {"name": "trace_why", "arguments": {}}})
    assert empty["result"]["isError"]


def test_mcp_stdio_loop_handles_garbage():
    out = io.StringIO()
    serve(example(), io.StringIO('not json\n{"jsonrpc":"2.0","id":1,"method":"ping"}\n'), out)
    replies = [json.loads(x) for x in out.getvalue().splitlines()]
    assert replies[0]["error"]["code"] == -32700 and replies[1]["result"] == {}


def test_bundled_demo_matches_examples():
    demo = demo_path()
    ours = sorted(p.relative_to(WORKSPACE) for p in WORKSPACE.rglob("*") if p.is_file())
    theirs = sorted(p.relative_to(demo) for p in demo.rglob("*") if p.is_file())
    assert ours == theirs
    for rel in ours:
        assert (WORKSPACE / rel).read_bytes() == (demo / rel).read_bytes(), rel


def test_committed_example_outputs_are_current():
    from trace_graph.cli import render
    out = ROOT / "examples" / "output"
    if not out.exists():
        pytest.skip("examples not generated yet")
    a = example()
    for fmt, name in (("json", "trace-graph.json"), ("md", "trace-graph.md"),
                      ("svg", "trace-graph.svg")):
        assert (out / name).read_text(encoding="utf-8") == render(a, fmt), name

"""Zero-dependency MCP server over stdio (newline-delimited JSON-RPC 2.0).

Implements initialize, notifications/initialized, ping, tools/list and tools/call with
four read-only tools over one graph: trace_why, trace_impact, trace_gaps, trace_summary.
The graph is loaded once at start (from a database, input folders or the demo) and never
written; no tool takes a file path, so a client cannot make the server read other files.
"""

from __future__ import annotations

import json
import sys
from typing import IO, Any

from . import __version__
from .engine import Analysis, impact, why
from .report.jsonout import impact_dict, why_dict
from .report.markdown import render_markdown, render_why_markdown
from .report.text import render_impact

SUPPORTED_PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"]
MAX_LINE = 1024 * 1024

TOOLS: list[dict[str, Any]] = [
    {
        "name": "trace_why",
        "description": "Why does this feature exist? Finds the best-matching item (a requirement "
                       "id like REQ-2, a ticket key, a PR number like #45, or free text such as "
                       "'export button') and returns its provenance chain: customer quote, "
                       "requirement, ticket, PR, test, release, with sources and link methods.",
        "inputSchema": {"type": "object", "required": ["query"], "properties": {
            "query": {"type": "string", "maxLength": 500,
                      "description": "An id or a few words describing the feature."}}},
    },
    {
        "name": "trace_impact",
        "description": "What does changing this item touch? Returns the trace lines it is on "
                       "and everything downstream of it (tickets, PRs, tests, releases).",
        "inputSchema": {"type": "object", "required": ["node"], "properties": {
            "node": {"type": "string", "maxLength": 500,
                     "description": "An id (REQ-2, BD-142, #45, v2.4.0) or words."}}},
    },
    {
        "name": "trace_gaps",
        "description": "Traceability gaps grouped by meaning: requirements with no customer "
                       "evidence, not ticketed, not built, untested, unreleased, work with no "
                       "requirement, and evidence nobody acted on.",
        "inputSchema": {"type": "object", "properties": {
            "kind": {"type": "string", "description": "Optional gap kind filter, e.g. untested."}}},
    },
    {
        "name": "trace_summary",
        "description": "The traceability score, every line station by station, and all gaps, "
                       "as Markdown.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _text(text: str, structured: dict[str, Any] | None = None) -> dict[str, Any]:
    res: dict[str, Any] = {"content": [{"type": "text", "text": text}]}
    if structured is not None:
        res["structuredContent"] = structured
    return res


def call_tool(a: Analysis, name: str, args: dict[str, Any]) -> dict[str, Any]:
    try:
        if name == "trace_why":
            q = str(args.get("query", ""))[:500]
            if not q.strip():
                raise ValueError("query is required")
            result = why(a, q)
            return _text(render_why_markdown(a, result), why_dict(result))
        if name == "trace_impact":
            q = str(args.get("node", ""))[:500]
            if not q.strip():
                raise ValueError("node is required")
            result = impact(a, q)
            return _text(render_impact(a, result), impact_dict(result))
        if name == "trace_gaps":
            kind = str(args.get("kind", "") or "")
            gaps = [g for g in a.gaps if not kind or g.kind == kind]
            lines = [f"- [{g.kind}] {g.message} ({g.source})" for g in gaps]
            text = f"{len(gaps)} gaps\n" + "\n".join(lines)
            return _text(text, {"gaps": [g.to_dict() for g in gaps]})
        if name == "trace_summary":
            return _text(render_markdown(a), {"score": a.score.to_dict()})
        return {"content": [{"type": "text", "text": f"Unknown tool: {name}"}], "isError": True}
    except Exception as exc:  # report tool errors to the client, never crash the server
        return {"content": [{"type": "text", "text": f"Error: {exc}"}], "isError": True}


def handle(a: Analysis, msg: Any) -> dict[str, Any] | None:
    if not (isinstance(msg, dict) and msg.get("jsonrpc") == "2.0"
            and isinstance(msg.get("method"), str)):
        return {"jsonrpc": "2.0", "id": msg.get("id") if isinstance(msg, dict) else None,
                "error": {"code": -32600, "message": "Invalid Request"}}
    notification = "id" not in msg
    method = msg["method"]
    params = msg.get("params") or {}

    def reply(result: dict[str, Any]) -> dict[str, Any] | None:
        return None if notification else {"jsonrpc": "2.0", "id": msg["id"], "result": result}

    def fail(code: int, message: str) -> dict[str, Any] | None:
        return None if notification else {"jsonrpc": "2.0", "id": msg["id"],
                                          "error": {"code": code, "message": message}}

    if method == "initialize":
        asked = params.get("protocolVersion") if isinstance(params, dict) else None
        return reply({
            "protocolVersion": asked if asked in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0],
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "trace-graph", "version": __version__},
            "instructions": "trace-graph answers 'why does this feature exist?' from a local "
                            "traceability graph (quote, requirement, ticket, PR, test, release). "
                            "Deterministic, read-only, no network access.",
        })
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return reply({})
    if method == "tools/list":
        return reply({"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name") if isinstance(params, dict) else None
        if not any(t["name"] == name for t in TOOLS):
            return fail(-32602, f"Unknown tool: {name}")
        args = params.get("arguments") or {}
        return reply(call_tool(a, str(name), args if isinstance(args, dict) else {}))
    return fail(-32601, f"Method not found: {method}")


def serve(a: Analysis, stdin: IO[str] | None = None, stdout: IO[str] | None = None) -> int:
    inp = stdin or sys.stdin
    out = stdout or sys.stdout
    for line in inp:
        if not line.strip():
            continue
        if len(line) > MAX_LINE:
            res: dict[str, Any] | None = {"jsonrpc": "2.0", "id": None,
                                          "error": {"code": -32600, "message": "Message too large"}}
        else:
            try:
                msg = json.loads(line)
            except ValueError:
                res = {"jsonrpc": "2.0", "id": None,
                       "error": {"code": -32700, "message": "Parse error"}}
            else:
                res = handle(a, msg)
        if res is not None:
            out.write(json.dumps(res, ensure_ascii=False) + "\n")
            out.flush()
    return 0

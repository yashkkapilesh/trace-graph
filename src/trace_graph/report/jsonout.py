"""JSON output: the score, every line, every gap, and the full graph."""

from __future__ import annotations

import json
from typing import Any

from .. import __version__
from ..engine import Analysis
from .design import context, finding


def to_dict(a: Analysis) -> dict[str, Any]:
    g = a.graph
    return {
        "tool": "trace-graph", "version": __version__, "project": a.project,
        "finding": finding(a), "context": context(a), "score": a.score.to_dict(),
        "lines": [ln.to_dict() for ln in a.lines],
        "gaps": [gap.to_dict() for gap in a.gaps],
        "nodes": [n.to_dict() for n in sorted(g.nodes.values(), key=lambda n: (n.stage, n.id))],
        "edges": [e.to_dict() for e in g.edges],
        "sources": [{"path": s.path, "parser": s.parser, "items": s.nodes} for s in g.sources],
    }


def render_json(a: Analysis) -> str:
    return json.dumps(to_dict(a), indent=2, ensure_ascii=False) + "\n"


def why_dict(result: dict[str, Any]) -> dict[str, Any]:
    m = result.get("match")
    return {
        "query": result["query"],
        "match": m.to_dict() if m else None,
        "alternatives": [{"id": n.id, "label": n.label, "score": s}
                         for n, s in result.get("alternatives", [])],
        "lines": [ln.to_dict() for ln in result.get("lines", [])],
        "chain": result.get("chain", {}),
        **({"narrative": result["narrative"]} if result.get("narrative") else {}),
    }


def impact_dict(result: dict[str, Any]) -> dict[str, Any]:
    m = result.get("match")
    return {"query": result["query"], "match": m.to_dict() if m else None,
            "lines": [ln.id for ln in result.get("lines", [])],
            "downstream": result.get("downstream", {})}

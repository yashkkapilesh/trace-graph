"""Markdown: for PR comments, wikis and docs. Plain tables, no HTML."""

from __future__ import annotations

from typing import Any

from ..badge import badge_markdown
from ..engine import GAP_KINDS, GAP_ORDER, Analysis
from ..models import LEXICAL, REQUIREMENT, STAGE_LABELS, STAGES
from .design import context, figures, finding


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _safe(md: str) -> str:
    """No raw HTML from the inputs survives into Markdown (PR comments render HTML)."""
    return md.replace("<", "&lt;").replace(">", "&gt;")


def render_markdown(a: Analysis) -> str:
    s = a.score
    out = [f"# {finding(a)}", "", context(a), "", badge_markdown(s.traceability), "",
           "| Figure | Value |", "|---|---:|"]
    out += [f"| {label[0].upper() + label[1:]} | {v}{sm} |" for v, sm, label in figures(a)]
    out += ["", "## Lines", ""]
    head = [STAGE_LABELS[st] for st in STAGES if st != REQUIREMENT]
    out.append("| Requirement | " + " | ".join(head) + " | Stations |")
    out.append("|---|" + "---|" * len(head) + "---:|")
    for ln in a.lines:
        cells = []
        for st in STAGES:
            if st == REQUIREMENT:
                continue
            ids = ln.stations[st].nodes
            cells.append(", ".join(f"`{_cell(a.node(i).label)}`" for i in ids[:3])
                         + (f" +{len(ids) - 3}" if len(ids) > 3 else "") if ids else "missing")
        out.append(f"| **{ln.id}** {_cell(ln.req.title)} | " + " | ".join(cells) +
                   f" | {ln.present}/6 |")
    out += ["", f"## Gaps to close ({len(a.gaps)})"]
    by_kind: dict[str, list[Any]] = {}
    for g in a.gaps:
        by_kind.setdefault(g.kind, []).append(g)
    if not a.gaps:
        out += ["", "No gaps."]
    for kind in GAP_ORDER:
        items = by_kind.get(kind)
        if not items:
            continue
        out += ["", f"### {GAP_KINDS[kind][0]} ({len(items)})", "", f"Fix: {GAP_KINDS[kind][1]}",
                ""]
        for g in items:
            hint = f" {g.hint[0].upper()}{g.hint[1:]}." if g.hint else ""
            src = f" (`{g.source}`)" if g.source else ""
            out.append(f"- {_cell(g.message)}{hint}{src}")
    inferred = [e for e in a.graph.edges if e.method == LEXICAL]
    if inferred:
        out += ["", "## Links inferred by similarity", "",
                "| From | To | Similarity | Shared terms |", "|---|---|---:|---|"]
        for e in inferred:
            out.append(f"| `{_cell(a.node(e.src).label)}` | `{_cell(a.node(e.dst).label)}` | "
                       f"{e.confidence:.2f} | {_cell(e.evidence.replace('shared terms: ', ''))} |")
    out += ["", "---", "", "Generated locally by [trace-graph](https://github.com/yashkkapilesh/"
            "trace-graph). Part of the PM tools family."]
    return _safe("\n".join(out) + "\n")


def render_why_markdown(a: Analysis, result: dict[str, Any]) -> str:
    match = result["match"]
    if match is None:
        return f"No item matches \u201c{result['query']}\u201d.\n"
    out = [f"## Why does \u201c{result['query']}\u201d exist?", "",
           f"Best match: `{match.label}` {match.title} (`{match.source}`)"]
    for ln in result["lines"]:
        out += ["", f"### {ln.id}: {ln.req.title}", "", "| Station | Item | Source |",
                "|---|---|---|"]
        for st in STAGES:
            ids = ln.stations[st].nodes
            if not ids:
                out.append(f"| {STAGE_LABELS[st]} | missing | |")
            for i in ids:
                n = a.node(i)
                out.append(f"| {STAGE_LABELS[st]} | `{_cell(n.label)}` {_cell(n.title)} | "
                           f"`{_cell(n.source)}` |")
    if not result["lines"]:
        out += ["", "Not traced to any requirement."]
    if result.get("narrative"):
        out += ["", result["narrative"]]
    return _safe("\n".join(out) + "\n")

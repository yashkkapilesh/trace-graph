"""Terminal output: the finding in bold, the key figures, the line map, then the gaps.

Fits 80 columns, aligns every column, uses colour only when asked (``color=True``): the
headline count and the tracks in the signature wine, yellow only for gap headings.
The map uses heavy track for id links, a double track for inferred links (hollow, like a
line under construction) and a dotted track for missing stations.
"""

from __future__ import annotations

import textwrap
from typing import Any

from ..engine import GAP_KINDS, GAP_ORDER, Analysis, Line, link_between
from ..models import LEXICAL, QUOTE, REQUIREMENT, STAGE_LABELS, STAGES
from .design import context, figures, finding, short_title, truncate

WIDTH = 80
WINE = "38;5;161"
NAME_W = 34
STEP = 8
SHORT = {"quote": "Quote", "requirement": "Req", "ticket": "Ticket", "pr": "PR", "test": "Test",
         "release": "Release"}


def _wrap(text: str, width: int) -> list[str]:
    return textwrap.wrap(" ".join(str(text).split()), width, break_long_words=True,
                         break_on_hyphens=False) or [""]


class _Paint:
    def __init__(self, color: bool):
        self.color = color

    def __call__(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.color and text else text


def map_rows(a: Analysis, sgr: _Paint) -> list[str]:
    head = " " * (2 + NAME_W)
    for i, s in enumerate(STAGES):
        label = SHORT[s]
        col = 2 + NAME_W + i * STEP
        pad = col - len(head) - (len(label) - 1) // 2 if i else col - len(head)
        head += " " * max(pad, 1 if i else 0) + label
    rows = [sgr("2", head.rstrip())]
    for ln in a.lines:
        name = truncate(f"{ln.id} {short_title(ln.req.title)}", NAME_W - 2)
        rows.append("  " + f"{name:<{NAME_W}}" + track(ln, sgr))
    return rows


def track(ln: Line, sgr: _Paint) -> str:
    out = ""
    for i, s in enumerate(STAGES):
        st = ln.stations[s]
        out += sgr(WINE, "\u25cf") if st.present else sgr("2", "\u25cb")
        if i == len(STAGES) - 1:
            break
        nxt = ln.stations[STAGES[i + 1]]
        if st.present and nxt.present:
            hollow = st.inferred if i == 0 else nxt.inferred
            out += sgr(WINE, ("\u2550" if hollow else "\u2501") * (STEP - 1))
        else:
            out += sgr("2", "\u2504" * (STEP - 1))
    return out


def render_text(a: Analysis, color: bool = False) -> str:
    sgr = _Paint(color)
    title = finding(a)
    lead = title.split(" ", 1)
    head = (sgr("1;" + WINE, lead[0]) + sgr("1", " " + lead[1])) if len(lead) == 2 and \
        lead[0].isdigit() else sgr("1", title)
    out = [f"trace-graph  {a.project}  ({len(a.graph.sources)} files)", "", head]
    out += _wrap(context(a), WIDTH)
    out.append("")
    names = ["Stations linked", "Traced end to end", "Gaps to close", "Links inferred"]
    for name, (value, small, _label) in zip(names, figures(a), strict=False):
        out.append(f"  {name:<24}{value + small:>8}")
    if a.lines:
        out.append("")
        out += map_rows(a, sgr)
        out.append(sgr("2", f"  {'':<{NAME_W}}\u2501 id link  \u2550 inferred  \u2504 missing"))
    out.append("")
    out += gap_rows(a, sgr)
    out.append("")
    out.append(sgr("2", "Why does a feature exist?  trace-graph why \"export button\""))
    return "\n".join(out) + "\n"


def gap_rows(a: Analysis, sgr: _Paint) -> list[str]:
    if not a.gaps:
        return [sgr("1", "No gaps to close.")]
    out = [sgr("1", f"Gaps to close ({len(a.gaps)})")]
    by_kind: dict[str, list[Any]] = {}
    for g in a.gaps:
        by_kind.setdefault(g.kind, []).append(g)
    ref_w = 10
    body_w = WIDTH - 4 - ref_w
    for kind in GAP_ORDER:
        items = by_kind.get(kind)
        if not items:
            continue
        out.append("")
        out.append("  " + sgr("33", GAP_KINDS[kind][0]))
        for g in items:
            node = a.graph.nodes.get(g.node)
            ref = truncate(node.label if node else g.node, ref_w - 1)
            msg = g.short_message(node.label if node else g.node) + (
                f" {g.hint[0].upper()}{g.hint[1:]}." if g.hint else "")
            lines = _wrap(msg, body_w)
            out.append(f"    {ref:<{ref_w}}{lines[0]}")
            out += [" " * (4 + ref_w) + ln for ln in lines[1:]]
            if g.source:
                out.append(" " * (4 + ref_w) + sgr("2", truncate(g.source, body_w)))
        fix = _wrap("Fix: " + GAP_KINDS[kind][1], body_w)
        out += [" " * (4 + ref_w) + sgr("2", ln) for ln in fix]
    return out


# --------------------------------------------------------------------------- why / impact


def _stop(a: Analysis, ln: Line, stage: str, sgr: _Paint, last: bool) -> list[str]:
    st = ln.stations[stage]
    label = f"{STAGE_LABELS[stage]:<12}"
    glyph = sgr(WINE, "\u25cf") if st.present else sgr("2", "\u25cb")
    nxt = None if last else ln.stations[STAGES[STAGES.index(stage) + 1]]
    if nxt is None:
        rail = " "
    elif st.present and nxt.present:
        hollow = st.inferred if stage == QUOTE else nxt.inferred
        rail = sgr(WINE, "\u2551" if hollow else "\u2503")
    else:
        rail = sgr("2", "\u2506")
    width = WIDTH - 19
    if not st.present:
        return [f"  {glyph}  {label} " + sgr("2", "missing"), f"  {rail}"]
    rows = []
    for k, nid in enumerate(st.nodes[:4]):
        n = a.node(nid)
        if stage == QUOTE:
            text = f"{n.label}  \u201c{n.title}\u201d"
        elif n.title.startswith(n.label):
            text = n.title
        elif n.title:
            text = f"{n.label}  {n.title}"
        else:
            text = n.label
        how = ""
        if stage == QUOTE:
            link = link_between(a.graph, nid, ln.id)
            if link:
                how = (f"inferred {link[1]:.2f}" if link[0] == LEXICAL else "linked by id")
        wrapped = _wrap(text, width)[:3]
        prefix = f"  {glyph}  {label} " if k == 0 else f"  {rail}  {'':<12} "
        rows.append(prefix + wrapped[0])
        rows += [f"  {rail}  {'':<12} " + w for w in wrapped[1:]]
        meta = n.source + (f"  {how}" if how else "")
        rows.append(f"  {rail}  {'':<12} " + sgr("2", truncate(meta, width)))
    if len(st.nodes) > 4:
        rows.append(f"  {rail}  {'':<12} " + sgr("2", f"+ {len(st.nodes) - 4} more"))
    return rows


def render_why(a: Analysis, result: dict[str, Any], color: bool = False) -> str:
    sgr = _Paint(color)
    q = result["query"]
    match = result["match"]
    if match is None:
        return f"No item matches \u201c{q}\u201d. Try an id such as REQ-2, BD-142 or #45.\n"
    out = [sgr("1", f"Why does \u201c{q}\u201d exist?")]
    kind = STAGE_LABELS[match.kind].lower() if match.kind != "pr" else "PR"
    out += _wrap(f"Best match: {match.label} \u201c{match.title}\u201d ({kind}, {match.source})",
                 WIDTH)
    lines: list[Line] = result["lines"]
    if not lines:
        out.append("")
        out.append(sgr("33", "Not traced to any requirement.") + " Connected items:")
        for stage, ids in result["chain"].items():
            labels = _wrap(", ".join(a.node(i).label for i in ids), WIDTH - 16)
            out.append(f"  {STAGE_LABELS[stage]:<14}{labels[0]}")
            out += [" " * 16 + rest for rest in labels[1:]]
    for ln in lines:
        out.append("")
        out.append(sgr("1", f"{ln.id}  ") + truncate(ln.req.title, WIDTH - len(ln.id) - 2))
        for i, stage in enumerate(STAGES):
            out += _stop(a, ln, stage, sgr, i == len(STAGES) - 1)
        if out[-1].strip() == "":
            out.pop()
        out.append(sgr("2", f"  {ln.present} of 6 stations linked") +
                   ("" if ln.complete else sgr("2", "; missing: " + ", ".join(
                       STAGE_LABELS[m].lower() if m != "pr" else "PR" for m in ln.missing))))
    if result.get("alternatives"):
        out.append("")
        alts = ", ".join(n.label for n, _ in result["alternatives"])
        out += [sgr("2", w) for w in _wrap(f"Other matches: {alts}", WIDTH)]
    if result.get("narrative"):
        out.append("")
        out += _wrap(result["narrative"], WIDTH)
    return "\n".join(out) + "\n"


def render_impact(a: Analysis, result: dict[str, Any], color: bool = False) -> str:
    sgr = _Paint(color)
    match = result["match"]
    if match is None:
        return f"No item matches \u201c{result['query']}\u201d.\n"
    out = [sgr("1", f"Changing {match.label} touches")]
    out += _wrap(f"{match.label} \u201c{match.title}\u201d ({match.source})", WIDTH)
    lines: list[Line] = result["lines"]
    out.append("")
    if lines:
        out.append(f"  {'Lines':<14}" + ", ".join(ln.id for ln in lines))
    else:
        out.append(f"  {'Lines':<14}none (not traced to a requirement)")
    for stage in STAGES:
        ids = result["downstream"].get(stage, [])
        if not ids or stage in (QUOTE, REQUIREMENT):
            continue
        labels = ", ".join(a.node(i).label for i in ids)
        wrapped = _wrap(labels, WIDTH - 18)
        out.append(f"  {STAGE_LABELS[stage]:<14}{len(ids):>2}  {wrapped[0]}")
        out += [" " * 20 + w for w in wrapped[1:]]
    if not result["downstream"]:
        out.append(sgr("2", "  Nothing downstream."))
    return "\n".join(out) + "\n"

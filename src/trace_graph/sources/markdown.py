"""Markdown / plain-text docs: requirement definitions and customer quotes.

Requirements: a line that *starts* with a requirement id (``- **REQ-2** ...``,
``### REQ-2: ...``, ``| REQ-2 | ... |``). Following indented lines belong to it, so an
``Evidence: interview-03.md:9`` line under a requirement links that quote explicitly.

Quotes: blockquote paragraphs and quoted sentences of 6+ words in research notes.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from ..ids import find_refs
from ..models import QUOTE, REQUIREMENT, Node, RawRef
from . import Context, Parsed, Source

EXTS = (".md", ".markdown", ".txt")
_LEAD = r"^\s{0,3}(?:#{1,6}\s+|[-*+]\s+|\d+[.)]\s+|\|\s*)?(?:\*\*|__|`)?"
_QUOTED = re.compile(r"[\"“]([^\"“”]{20,600})[\"”]")
_H1 = re.compile(r"^#\s+(.+?)\s*$")
_META = re.compile(r"^(?:evidence|source|traces?|refs?|see|links?)\s*:", re.I)
_SPEAKER = re.compile(r"^(?:interview|call|session)\s*[\w-]*\s*[:–-]\s*([A-Z][\w'-]+)", re.I)


def detect(rel: str, head: str) -> bool:
    return rel.lower().endswith(EXTS)


def _speaker(rel: str, h1: str) -> str:
    m = _SPEAKER.match(h1)
    if m:
        return m.group(1)
    stem = PurePosixPath(rel).stem
    return stem if len(stem) <= 14 else stem[:13] + "…"


def parse(ctx: Context, rel: str, text: str) -> Parsed:
    lines = text.splitlines()
    nodes: list[Node] = []
    refs: list[RawRef] = []
    alt = "|".join(re.escape(p) for p in ctx.req_prefixes)
    lead = re.compile(_LEAD + rf"((?:{alt})-\d{{1,6}})(?:\*\*|__|`)?(?![A-Za-z0-9-])")
    h1 = next((m.group(1) for ln in lines if (m := _H1.match(ln))), "")
    speaker = _speaker(rel, h1)
    req_lines: set[int] = set()

    i = 0
    while i < len(lines):
        line = lines[i]
        m = lead.match(line)
        rid = m.group(1) if m else None
        if rid:
            body = [line]
            j = i + 1
            while j < len(lines) and lines[j].strip() and (lines[j][:1] in " \t") \
                    and not lead.match(lines[j]):
                body.append(lines[j])
                j += 1
            raw = "\n".join(body)
            prose = " ".join(_strip_md(b if k else b[m.end():]) for k, b in enumerate(body)
                             if not _META.match(b.strip()))
            title = re.split(r"(?<=[a-z0-9)])\.\s", prose, maxsplit=1)[0].rstrip(".")
            nodes.append(Node(rid, REQUIREMENT, ctx.clean(title), ctx.clean(_strip_md(raw)),
                              f"{rel}:{i + 1}", attrs={"doc": h1}))
            for r in find_refs(rid, raw, f"{rel}:{i + 1}"):
                if r.target != rid:
                    refs.append(r)
            req_lines.update(range(i, j))
            i = j
            continue
        i += 1

    defines_reqs = bool(req_lines)
    i = 0
    while i < len(lines):
        if i in req_lines:
            i += 1
            continue
        line = lines[i]
        if line.lstrip().startswith(">"):
            start = i
            buf = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                buf.append(lines[i].lstrip()[1:].strip())
                i += 1
            quote = " ".join(b for b in buf if b).strip()
            quote = quote.strip("\"“” ")
            if len(quote.split()) >= 5:
                nodes.append(_quote(ctx, rel, start + 1, i, quote, speaker))
            continue
        if not defines_reqs:
            for m in _QUOTED.finditer(line):
                q = m.group(1).strip()
                if len(q.split()) >= 6:
                    nodes.append(_quote(ctx, rel, i + 1, i + 1, q, speaker))
        i += 1
    return nodes, refs


def _quote(ctx: Context, rel: str, start: int, end: int, text: str, speaker: str) -> Node:
    speaker = ctx.clean(speaker)
    clean = ctx.clean(text)
    return Node(f"Q:{rel}:{start}", QUOTE, clean, clean, f"{rel}:{start}",
                attrs={"short": f"{speaker} L{start}", "speaker": speaker,
                       "line_start": start, "line_end": end, "file": rel})


def _strip_md(s: str) -> str:
    s = re.sub(r"[*_`]{1,2}", "", s)
    s = s.strip(" |:-–—")
    return re.sub(r"\s*\|\s*", " ", s).strip()


SOURCE = Source("markdown", 90, detect, parse)

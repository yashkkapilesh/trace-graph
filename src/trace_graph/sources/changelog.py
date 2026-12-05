"""CHANGELOG.md / RELEASES.md: one release node per version heading.

Understands Keep a Changelog (``## [2.4.0] - 2026-11-14``) and plain ``## v2.4.0`` headings.
Everything under a heading (PR numbers, ticket keys) links into that release.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from ..ids import find_refs
from ..models import RELEASE, Node, RawRef
from . import Context, Parsed, Source

_HEAD = re.compile(r"^#{1,3}\s+\[?v?(\d{1,4}\.\d{1,4}\.\d{1,4})\]?(?:\s*[-–(]\s*"
                   r"(\d{4}-\d{2}-\d{2}))?")


def detect(rel: str, head: str) -> bool:
    name = PurePosixPath(rel).name.lower()
    if not name.endswith((".md", ".markdown", ".txt")):
        return False
    if name.startswith(("changelog", "changes", "releases", "history", "release-notes")):
        return True
    return sum(1 for ln in head.splitlines() if _HEAD.match(ln)) >= 2


def parse(ctx: Context, rel: str, text: str) -> Parsed:
    nodes: list[Node] = []
    refs: list[RawRef] = []
    lines = text.splitlines()
    heads = [(i, m) for i, ln in enumerate(lines) if (m := _HEAD.match(ln))]
    for k, (i, m) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        vid = f"v{m.group(1)}"
        date = m.group(2) or ""
        body = "\n".join(lines[i + 1:end])
        title = f"{vid} ({date})" if date else vid
        nodes.append(Node(vid, RELEASE, title, ctx.clean(body.strip()), f"{rel}:{i + 1}",
                          attrs={"date": date} if date else {}))
        for r in find_refs(vid, body, f"{rel}:{i + 2}"):
            if r.kind != "version":
                refs.append(r)
    return nodes, refs


SOURCE = Source("changelog", 30, detect, parse)

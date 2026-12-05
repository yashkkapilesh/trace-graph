"""``git log`` output saved to a file (the default format, or ``--format=fuller``).

A squash-merge subject ending in ``(#45)`` is folded into PR #45; other commits become
PR-stage nodes of their own (``abc1234``). Trailers such as ``Implements: REQ-2`` or
``Refs: BD-142`` are explicit links. Author names and emails are never stored.

Produce the file with ``git log --no-merges > git-log.txt`` (add ``-n 500`` to cap it).
"""

from __future__ import annotations

import re

from ..ids import find_refs
from ..models import PR, Node, RawRef
from . import Context, Parsed, Source

_COMMIT = re.compile(r"^commit ([0-9a-f]{7,40})\b", re.M)
_SQUASH = re.compile(r"\(#(\d{1,6})\)\s*$")
_HEADER = re.compile(r"^(Author|AuthorDate|Commit|CommitDate|Date|Merge):", re.I)


def detect(rel: str, head: str) -> bool:
    return bool(re.match(r"\s*commit [0-9a-f]{7,40}\b", head))


def commit_nodes(ctx: Context, sha: str, message: str, where: str,
                 url: str = "") -> tuple[list[Node], list[RawRef]]:
    lines = [ln for ln in message.strip().splitlines()]
    subject = lines[0].strip() if lines else ""
    body = "\n".join(lines[1:]).strip()
    m = _SQUASH.search(subject)
    if m:
        nid = f"#{int(m.group(1))}"
        title = _SQUASH.sub("", subject).strip()
        node = Node(nid, PR, ctx.clean(title), ctx.clean(f"{title}\n{body}"), where, url=url,
                    attrs={"from": "git", "commit": sha[:7]})
    else:
        nid = f"c:{sha[:12]}"
        node = Node(nid, PR, ctx.clean(subject), ctx.clean(f"{subject}\n{body}"), where, url=url,
                    attrs={"commit": sha[:7], "sub": "commit"})
    refs = [r for r in find_refs(nid, f"{subject}\n{body}", where)
            if r.target != nid and r.kind not in ("version", "sha")
            and not (m and r.target == nid)]
    return [node], refs


def parse(ctx: Context, rel: str, text: str) -> Parsed:
    nodes: list[Node] = []
    refs: list[RawRef] = []
    starts = [(m.start(), m.group(1), text.count("\n", 0, m.start()) + 1)
              for m in _COMMIT.finditer(text)]
    for k, (pos, sha, line) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(text)
        block = text[pos:end].splitlines()[1:]
        msg = "\n".join(ln[4:] if ln.startswith("    ") else ln for ln in block
                        if not _HEADER.match(ln))
        n, r = commit_nodes(ctx, sha, msg, f"{rel}:{line}")
        nodes += n
        refs += r
    return nodes, refs


SOURCE = Source("git-log", 25, detect, parse)

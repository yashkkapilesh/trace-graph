"""Linear and Jira CSV exports (and any CSV with an id/key column and a title column).

Rows become tickets. If the id column holds requirement ids (``REQ-7``), rows become
requirements instead, so a requirements export from any tool works too. People columns
(assignee, creator, reporter) are never read.
"""

from __future__ import annotations

import csv
import io

from ..ids import KEY, find_refs, normalize_version
from ..models import REQUIREMENT, TICKET, Node, RawRef
from . import Context, Parsed, Source

ID_COLS = ("issue key", "id", "key", "identifier", "issue id", "ticket", "requirement id")
TITLE_COLS = ("summary", "title", "name", "requirement")
TEXT_COLS = ("description", "body", "details", "acceptance criteria")
LINK_COLS = ("parent issue", "parent", "related issues", "linked issues", "blocks",
             "epic link", "outward issue link", "inward issue link", "relates to", "traces to",
             "requirement", "requirements")
VERSION_COLS = ("fix version/s", "fix versions", "fix version", "release", "milestone")
ATTR_COLS = {"status": "status", "issue type": "type", "type": "type", "priority": "priority",
             "labels": "labels", "project": "project", "team": "team"}
MAX_ROWS = 20000


def _col(header: list[str], names: tuple[str, ...]) -> int | None:
    low = [h.strip().lower() for h in header]
    for n in names:
        if n in low:
            return low.index(n)
    return None


def detect(rel: str, head: str) -> bool:
    if not rel.lower().endswith(".csv"):
        return False
    try:
        header = next(csv.reader(io.StringIO(head)))
    except (StopIteration, csv.Error):
        return False
    return _col(header, ID_COLS) is not None and _col(header, TITLE_COLS) is not None


def parse(ctx: Context, rel: str, text: str) -> Parsed:
    reader = csv.reader(io.StringIO(text))
    header = next(reader, [])
    id_i, title_i = _col(header, ID_COLS), _col(header, TITLE_COLS)
    if id_i is None or title_i is None:
        return [], []
    low = [h.strip().lower() for h in header]
    text_is = [i for i, h in enumerate(low) if h in TEXT_COLS]
    link_is = [i for i, h in enumerate(low) if h in LINK_COLS or h.startswith(LINK_COLS)]
    ver_is = [i for i, h in enumerate(low) if h in VERSION_COLS or h.startswith("fix version")]
    attr_is = {i: ATTR_COLS[h] for i, h in enumerate(low) if h in ATTR_COLS}
    nodes: list[Node] = []
    refs: list[RawRef] = []
    for rowno, row in enumerate(reader, start=2):
        if rowno > MAX_ROWS:
            break
        if len(row) <= max(id_i, title_i):
            continue
        rid = row[id_i].strip()
        if not rid:
            continue
        kind = REQUIREMENT if ctx.req_re.fullmatch(rid) else TICKET
        if kind == TICKET and not KEY.fullmatch(rid) and not rid.lstrip("#").isdigit():
            continue
        if rid.isdigit():
            rid = f"#{rid}"
        title = ctx.clean(row[title_i].strip())
        desc = ctx.clean("\n".join(row[i] for i in text_is if i < len(row) and row[i].strip()))
        where = f"{rel}:{rowno}"
        attrs = {name: row[i].strip() for i, name in attr_is.items() if i < len(row)
                 and row[i].strip()}
        nodes.append(Node(rid, kind, title, f"{title}\n{desc}".strip(), where, attrs=attrs))
        for r in find_refs(rid, desc, where):
            if r.target != rid and r.kind != "version":
                refs.append(r)
        for i in link_is:
            if i < len(row):
                for r in find_refs(rid, row[i], where):
                    if r.target != rid:
                        r.explicit = True
                        refs.append(r)
        for i in ver_is:
            if i < len(row):
                for part in row[i].replace(";", ",").split(","):
                    v = normalize_version(part)
                    if v:
                        refs.append(RawRef(rid, v, "version", True, where))
    return nodes, refs


SOURCE = Source("csv", 20, detect, parse)

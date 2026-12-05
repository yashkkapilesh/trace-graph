"""Test files: one test node per test function, ``it(...)``/``test(...)`` or Gherkin scenario.

The test's name, docstring and comments are its text, so ``# covers: REQ-6``, a docstring "Covers
REQ-1" and ``@REQ-5`` tags are explicit links, and a descriptive name such as
``test_weekly_report_email_sends_to_all_recipients`` can be matched by similarity.
Test files are read as text and never imported or run.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from ..ids import find_refs
from ..models import TEST, Node, RawRef
from . import Context, Parsed, Source

_PY_DEF = re.compile(r"^(\s*)(?:async\s+)?def\s+(test_\w+)\s*\(", re.M)
_GO_DEF = re.compile(r"^func\s+(Test\w+)\s*\(", re.M)
_JS_IT = re.compile(r"""^\s*(?:it|test)(?:\.\w+)?\(\s*(['"`])(.{3,200}?)\1""", re.M)
_SCENARIO = re.compile(r"^\s*Scenario(?: Outline)?:\s*(.+)$")
_FEATURE = re.compile(r"^\s*Feature:\s*(.+)$")
_TAGS = re.compile(r"^\s*(@[\w-]+(?:\s+@[\w-]+)*)\s*$")


def detect(rel: str, head: str) -> bool:
    name = PurePosixPath(rel).name
    return bool(re.match(r"test_.+\.py$|.+_test\.(py|go)$|.+\.(test|spec)\.[jt]sx?$|.+\.feature$",
                         name))


def _node(ctx: Context, rel: str, line: int, name: str, text: str, kind: str) -> Node:
    return Node(f"T:{rel}::{name}", TEST, name, ctx.clean(text), f"{rel}:{line}",
                attrs={"name": name, "framework": kind, "file": rel})


def parse(ctx: Context, rel: str, text: str) -> Parsed:
    if rel.endswith(".feature"):
        return _gherkin(ctx, rel, text)
    nodes: list[Node] = []
    refs: list[RawRef] = []
    lines = text.splitlines()
    if rel.endswith(".py"):
        defs = [(m.start(2), m.group(2), len(m.group(1))) for m in _PY_DEF.finditer(text)]
        kind = "pytest"
    elif rel.endswith(".go"):
        defs = [(m.start(), m.group(1), 0) for m in _GO_DEF.finditer(text)]
        kind = "go"
    else:
        defs = [(m.start(), m.group(2), 0) for m in _JS_IT.finditer(text)]
        kind = "js"
    for k, (pos, name, _indent) in enumerate(defs):
        line = text.count("\n", 0, pos) + 1
        end_pos = defs[k + 1][0] if k + 1 < len(defs) else len(text)
        body_lines = text[pos:end_pos].splitlines()
        while len(body_lines) > 1 and (not body_lines[-1].strip()
                                       or body_lines[-1].strip().startswith(("#", "//", "@"))):
            body_lines.pop()  # those comments belong to the next test
        # Comments directly above the test count too ("# covers: REQ-6").
        above: list[str] = []
        j = line - 2
        while j >= 0 and lines[j].strip().startswith(("#", "//", "@")):
            above.insert(0, lines[j].strip())
            j -= 1
        notes = above + [ln.strip() for ln in body_lines[1:]
                         if ln.strip().startswith(("#", "//", '"""', "'''", "/*", "*"))
                         or '"""' in ln]
        doc = " ".join(n.strip("#/*\"' ") for n in notes)
        nid = f"T:{rel}::{name}"
        nodes.append(_node(ctx, rel, line, name, f"{name}\n{doc}", kind))
        for r in find_refs(nid, "\n".join(notes), f"{rel}:{line}"):
            if r.kind not in ("version", "sha", "pr"):
                r.explicit = True  # a reference in a test's own comments is deliberate
                refs.append(r)
    return nodes, refs


def _gherkin(ctx: Context, rel: str, text: str) -> Parsed:
    nodes: list[Node] = []
    refs: list[RawRef] = []
    feature_tags: list[str] = []
    pending: list[str] = []
    feature = ""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if m := _TAGS.match(line):
            pending += m.group(1).split()
            continue
        if m := _FEATURE.match(line):
            feature, feature_tags, pending = m.group(1).strip(), pending, []
            continue
        if m := _SCENARIO.match(line):
            name = m.group(1).strip()
            steps = []
            for nxt in lines[i + 1:]:
                if _SCENARIO.match(nxt) or _TAGS.match(nxt):
                    break
                if nxt.strip():
                    steps.append(nxt.strip())
            tags = feature_tags + pending
            pending = []
            nid = f"T:{rel}::{name}"
            nodes.append(_node(ctx, rel, i + 1, name, f"{feature}: {name}\n" + "\n".join(steps),
                               "gherkin"))
            for t in tags:
                for r in find_refs(nid, t.lstrip("@"), f"{rel}:{i + 1}"):
                    r.explicit = True
                    refs.append(r)
    return nodes, refs


SOURCE = Source("tests", 35, detect, parse)

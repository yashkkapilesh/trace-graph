"""Analysis over the graph: trace lines, gaps, the traceability score, why and impact.

A *line* is one requirement and every station connected to it:
quotes upstream; tickets, PRs/commits, tests and releases downstream (directly or through
the requirement's tickets and PRs). Everything here is deterministic.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .ingest import ingest
from .link import DEFAULT_MIN_SIMILARITY, build_edges
from .models import (
    LEXICAL,
    PR,
    QUOTE,
    RELEASE,
    REQUIREMENT,
    STAGE_INDEX,
    STAGE_LABELS,
    STAGES,
    TEST,
    TICKET,
    Graph,
    Node,
    sort_key,
)
from .sources import Context
from .text import TfIdf


def build_graph(paths: list[str | Path], ctx: Context | None = None, project: str = "",
                min_similarity: float = DEFAULT_MIN_SIMILARITY, lexical: bool = True) -> Graph:
    """Ingest files/folders and link them into a graph."""
    result = ingest(paths, ctx, project)
    build_edges(result.graph, result.refs, min_similarity, lexical)
    result.graph.meta["min_similarity"] = str(min_similarity)
    result.graph.meta["skipped"] = str(len(result.skipped))
    return result.graph


# --------------------------------------------------------------------------- lines


@dataclass
class Station:
    stage: str
    nodes: list[str] = field(default_factory=list)
    inferred: bool = False  # every path to this station uses a similarity link

    @property
    def present(self) -> bool:
        return bool(self.nodes)


@dataclass
class Line:
    req: Node
    stations: dict[str, Station]

    @property
    def id(self) -> str:
        return self.req.id

    @property
    def present(self) -> int:
        return sum(1 for s in self.stations.values() if s.present)

    @property
    def complete(self) -> bool:
        return self.present == len(STAGES)

    @property
    def missing(self) -> list[str]:
        return [s for s in STAGES if not self.stations[s].present]

    def contains(self, node_id: str) -> bool:
        return any(node_id in s.nodes for s in self.stations.values())

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.req.title, "source": self.req.source,
                "complete": self.complete, "present": self.present, "missing": self.missing,
                "stations": {k: {"nodes": v.nodes, "inferred": v.inferred}
                             for k, v in self.stations.items()}}


def trace_lines(graph: Graph) -> list[Line]:
    down = graph.downstream()
    up = graph.upstream()
    lines = []
    for req in sorted(graph.by_kind(REQUIREMENT), key=_doc_order):
        found: dict[str, dict[str, bool]] = {s: {} for s in STAGES}  # node -> inferred?
        found[REQUIREMENT][req.id] = False
        for e in up.get(req.id, []):
            if graph.nodes[e.src].kind == QUOTE:
                _keep(found[QUOTE], e.src, e.method == LEXICAL)
        # Downstream walk, remembering whether the path used a similarity link.
        queue: deque[tuple[str, bool]] = deque([(req.id, False)])
        best: dict[str, bool] = {req.id: False}
        while queue:
            nid, inferred = queue.popleft()
            for e in sorted(down.get(nid, []), key=lambda e: e.dst):
                dst = graph.nodes[e.dst]
                inf = inferred or e.method == LEXICAL
                if dst.kind == QUOTE or dst.kind == REQUIREMENT:
                    continue
                if e.dst in best and (best[e.dst] is False or inf):
                    continue
                best[e.dst] = inf
                queue.append((e.dst, inf))
        for nid, inf in best.items():
            kind = graph.nodes[nid].kind
            if kind != REQUIREMENT:
                _keep(found[kind], nid, inf)
        stations = {}
        for s in STAGES:
            ids = sorted(found[s], key=lambda i: sort_key(graph.nodes[i]))
            stations[s] = Station(s, ids, bool(ids) and all(found[s][i] for i in ids))
        lines.append(Line(req, stations))
    return lines


def _doc_order(n: Node) -> tuple[str, int, tuple[Any, ...]]:
    file, _, line = n.source.rpartition(":")
    return (file, int(line) if line.isdigit() else 0, sort_key(n))


def _keep(bucket: dict[str, bool], nid: str, inferred: bool) -> None:
    bucket[nid] = bucket.get(nid, True) and inferred


# --------------------------------------------------------------------------- gaps

GAP_KINDS: dict[str, tuple[str, str]] = {
    # kind: (group title, fix)
    "no-evidence": ("Requirements with no customer evidence",
                    "Link the interview, call or data that motivated it (an "
                    "“Evidence: notes.md:12” line under the requirement), or label it a bet."),
    "no-ticket": ("Specified but never ticketed",
                  "Create a ticket that mentions the requirement id, or move it out of scope."),
    "not-built": ("Ticketed but not built",
                  "Mention the ticket key in the PR description or a commit trailer "
                  "(“Refs: BD-163”)."),
    "untested": ("Built but not tested",
                 "Add a test that names the requirement or ticket in a comment, docstring or tag "
                 "(“# covers: REQ-6”)."),
    "unreleased": ("Built but not released",
                   "Add the PR number to the changelog entry of the release that ships it."),
    "unplanned-work": ("Work with no requirement",
                       "Link the ticket to the requirement it serves, or add the requirement it "
                       "implies to the spec."),
    "untraced-change": ("Changes with no ticket",
                        "Mention a ticket or requirement in the PR description."),
    "untraced-test": ("Tests with no requirement",
                      "Name the requirement the test protects in a comment or tag."),
    "unused-evidence": ("Evidence nobody acted on",
                        "Decide: write a requirement for it, or note why not."),
    "dangling-ref": ("References to things that are not in the inputs",
                     "Add the missing export, or fix the id."),
}
GAP_ORDER = list(GAP_KINDS)
_DOWN_GAP = {TICKET: "no-ticket", PR: "not-built", TEST: "untested", RELEASE: "unreleased"}


@dataclass
class Gap:
    kind: str
    node: str          # node id the gap is about
    message: str
    source: str = ""
    hint: str = ""     # e.g. closest requirement for unused evidence

    def short_message(self, ref: str) -> str:
        """The message without its leading id (for layouts with an id column)."""
        msg = self.message
        for pre in (f"{ref}: ", f"{ref} "):
            if msg.startswith(pre):
                rest = msg[len(pre):]
                return rest[:1].upper() + rest[1:]
        return msg

    @property
    def group(self) -> str:
        return GAP_KINDS[self.kind][0]

    @property
    def fix(self) -> str:
        return GAP_KINDS[self.kind][1]

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "group": self.group, "node": self.node,
                "message": self.message, "source": self.source, "hint": self.hint,
                "fix": self.fix}


def find_gaps(graph: Graph, lines: list[Line]) -> list[Gap]:
    gaps: list[Gap] = []
    for ln in lines:
        rid, src = ln.id, ln.req.source
        if not ln.stations[QUOTE].present:
            gaps.append(Gap("no-evidence", rid, f"{rid} has no quote, call or research note "
                            "behind it.", src))
        downstream = [TICKET, PR, TEST, RELEASE]
        present = [s for s in downstream if ln.stations[s].present]
        last = STAGE_INDEX[present[-1]] if present else STAGE_INDEX[REQUIREMENT]
        for s in downstream:
            if ln.stations[s].present:
                continue
            if STAGE_INDEX[s] < last:  # a hole in the middle of the line
                gaps.append(Gap(_DOWN_GAP[s], rid, _hole_message(rid, s), src))
            elif STAGE_INDEX[s] == last + 1:  # where the line stops
                gaps.append(Gap(_DOWN_GAP[s], rid, _end_message(rid, s), src))
                break
    in_line: set[str] = set()
    for ln in lines:
        for st in ln.stations.values():
            in_line.update(st.nodes)
    down = graph.downstream()
    up = graph.upstream()
    orphan_tickets = [n for n in graph.by_kind(TICKET) if n.id not in in_line]
    covered: set[str] = set()
    for t in orphan_tickets:
        reach = _reach(down, t.id)
        covered |= reach
        rest = [graph.nodes[i] for i in sorted(reach) if graph.nodes[i].kind in (PR, TEST)]
        extra = f" It led to {', '.join(n.label for n in rest)}." if rest else ""
        gaps.append(Gap("unplanned-work", t.id, f"{t.id} “{t.title}” is not traced to "
                        f"any requirement.{extra}", t.source))
    for p in graph.by_kind(PR):
        if p.id not in in_line and p.id not in covered:
            gaps.append(Gap("untraced-change", p.id, f"{p.label} “{p.title}” has no "
                            "ticket or requirement.", p.source))
    for t in graph.by_kind(TEST):
        if t.id not in in_line and t.id not in covered:
            gaps.append(Gap("untraced-test", t.id, f"{t.label} is not linked to a requirement.",
                            t.source))
    tfidf: TfIdf | None = None
    for q in graph.by_kind(QUOTE):
        if q.id in in_line or any(graph.nodes[e.dst].kind == REQUIREMENT
                                  for e in down.get(q.id, [])):
            continue
        hint = ""
        reqs = graph.by_kind(REQUIREMENT)
        if reqs:
            if tfidf is None:
                from .link import strip_refs
                tfidf = TfIdf({n.id: strip_refs(f"{n.title}\n{n.text}")
                               for n in graph.nodes.values()})
            score, rid = max((tfidf.cosine(q.id, r.id), r.id) for r in reqs)
            if score > 0.05:
                hint = f"closest requirement {rid} (similarity {score:.2f})"
        gaps.append(Gap("unused-evidence", q.id, f"{q.label}: “{q.title}”",
                        q.source, hint))
    _ = up
    for ref in graph.dangling:
        gaps.append(Gap("dangling-ref", ref.node_id, f"{ref.target} is referenced but not in "
                        "the inputs.", ref.where))
    order = {ln.id: i for i, ln in enumerate(lines)}

    def gap_key(g: Gap) -> tuple[Any, ...]:
        if g.node in order:
            return (GAP_ORDER.index(g.kind), 0, order[g.node])
        node = graph.nodes.get(g.node)
        return (GAP_ORDER.index(g.kind), 1, sort_key(node) if node else (9, g.node))

    gaps.sort(key=gap_key)
    return gaps


def _hole_message(rid: str, stage: str) -> str:
    return {TICKET: f"{rid} was built without a ticket.",
            PR: f"{rid} has tests or a release but no PR or commit.",
            TEST: f"{rid} shipped without a linked test.",
            RELEASE: f"{rid} is not in a release."}[stage]


def _end_message(rid: str, stage: str) -> str:
    return {TICKET: f"{rid} stops at the spec: no ticket, PR, test or release.",
            PR: f"{rid} stops at the ticket: no PR or commit yet.",
            TEST: f"{rid} stops at the PR: no test and no release.",
            RELEASE: f"{rid} is built and tested but not in any release."}[stage]


def _reach(adj: dict[str, list[Any]], start: str) -> set[str]:
    seen = {start}
    stack = [start]
    while stack:
        for e in adj.get(stack.pop(), []):
            if e.dst not in seen:
                seen.add(e.dst)
                stack.append(e.dst)
    return seen


# --------------------------------------------------------------------------- score


@dataclass
class Score:
    lines: int
    complete: int
    stations_present: int
    stations_total: int
    gaps: int
    inferred_links: int
    links: int
    nodes: int

    @property
    def traceability(self) -> float:
        return 100.0 * self.stations_present / self.stations_total if self.stations_total else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {"traceability": round(self.traceability, 1), "lines": self.lines,
                "complete_lines": self.complete, "stations_present": self.stations_present,
                "stations_total": self.stations_total, "gaps": self.gaps,
                "links": self.links, "inferred_links": self.inferred_links, "nodes": self.nodes}


@dataclass
class Analysis:
    graph: Graph
    lines: list[Line]
    gaps: list[Gap]
    score: Score

    @property
    def project(self) -> str:
        return self.graph.meta.get("project", "this project")

    def node(self, nid: str) -> Node:
        return self.graph.nodes[nid]

    def stage_counts(self) -> dict[str, int]:
        return {s: len(self.graph.by_kind(s)) for s in STAGES}


def analyze(graph: Graph) -> Analysis:
    lines = trace_lines(graph)
    gaps = find_gaps(graph, lines)
    present = sum(ln.present for ln in lines)
    score = Score(len(lines), sum(ln.complete for ln in lines), present,
                  len(lines) * len(STAGES), len(gaps),
                  sum(1 for e in graph.edges if e.method == LEXICAL), len(graph.edges),
                  len(graph.nodes))
    return Analysis(graph, lines, gaps, score)


# --------------------------------------------------------------------------- why / impact


def search(graph: Graph, query: str, limit: int = 5) -> list[tuple[Node, float]]:
    """Exact id/label match first, then TF-IDF over titles and text."""
    q = query.strip()
    if not q:
        return []
    low = q.lower().lstrip("#")
    for n in sorted(graph.nodes.values(), key=sort_key):
        ids = {n.id.lower().lstrip("#"), n.label.lower().lstrip("#")}
        if low in ids or (n.id.startswith("c:") and len(low) >= 7 and n.id[2:].startswith(low)):
            return [(n, 1.0)]
    docs = {n.id: f"{n.id} {n.title}\n{n.text}" for n in graph.nodes.values()}
    tfidf = TfIdf(docs)
    hits = tfidf.search(q, docs)
    # Prefer requirements on near-ties: "why does X exist" is about the spec.
    ranked = sorted(hits, key=lambda h: (-(h[1] + (0.05 if graph.nodes[h[0]].kind ==
                                                   REQUIREMENT else 0.0)), h[0]))
    return [(graph.nodes[k], s) for k, s in ranked[:limit]]


def why(analysis: Analysis, query: str) -> dict[str, Any]:
    hits = search(analysis.graph, query)
    if not hits:
        return {"query": query, "match": None, "alternatives": [], "lines": [], "chain": {}}
    match, score = hits[0]
    lines = [ln for ln in analysis.lines if ln.contains(match.id)]
    chain = _chain(analysis.graph, match.id)
    return {"query": query, "match": match, "score": round(score, 3),
            "alternatives": [(n, round(s, 3)) for n, s in hits[1:4]],
            "lines": lines, "chain": chain}


def impact(analysis: Analysis, query: str) -> dict[str, Any]:
    hits = search(analysis.graph, query)
    if not hits:
        return {"query": query, "match": None, "lines": [], "downstream": {}}
    match = hits[0][0]
    lines = [ln for ln in analysis.lines if ln.contains(match.id)]
    down = _reach(analysis.graph.downstream(), match.id) - {match.id}
    # Stations further down the same lines are touched too (e.g. a PR's tests).
    for ln in lines:
        for st in ln.stations.values():
            down.update(i for i in st.nodes if analysis.graph.nodes[i].stage > match.stage)
    by_stage: dict[str, list[str]] = {}
    for nid in sorted(down, key=lambda i: sort_key(analysis.graph.nodes[i])):
        by_stage.setdefault(analysis.graph.nodes[nid].kind, []).append(nid)
    return {"query": query, "match": match, "lines": lines, "downstream": by_stage}


def _chain(graph: Graph, nid: str) -> dict[str, list[str]]:
    """Every ancestor and descendant of a node, grouped by stage."""
    nodes = _reach(graph.downstream(), nid)
    up = graph.upstream()
    seen = {nid}
    stack = [nid]
    while stack:
        for e in up.get(stack.pop(), []):
            if e.src not in seen:
                seen.add(e.src)
                stack.append(e.src)
    nodes |= seen
    out: dict[str, list[str]] = {}
    for i in sorted(nodes, key=lambda i: sort_key(graph.nodes[i])):
        out.setdefault(graph.nodes[i].kind, []).append(i)
    return out


def link_between(graph: Graph, a: str, b: str) -> tuple[str, float] | None:
    idx = graph.edge_index()
    e = idx.get((a, b)) or idx.get((b, a))
    return (e.method, e.confidence) if e else None


__all__ = ["STAGE_LABELS", "Analysis", "Gap", "Line", "Score", "analyze", "build_graph",
           "find_gaps", "impact", "search", "trace_lines", "why"]

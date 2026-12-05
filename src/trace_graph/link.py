"""Link nodes: resolve references by id, then infer missing links by TF-IDF similarity.

Rules, strongest first:
1. explicit: a reference on a line with a trailer/keyword (Implements:, Closes, Evidence:,
   Refs:, Covers:), a file:line pointer to a quote, a Gherkin tag, a CSV link column.
2. mention: an id that appears anywhere in the text.
3. lexical: cosine similarity of TF-IDF vectors between adjacent stages, only where an
   item has no id link of that kind yet. Confidence is the cosine score.
Edges always point upstream -> downstream. Links within one stage are ignored.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from .ids import FILELINE, KEY, PR_REF, SHA
from .models import (
    EXPLICIT,
    LEXICAL,
    MENTION,
    METHOD_RANK,
    PR,
    QUOTE,
    REQUIREMENT,
    TEST,
    TICKET,
    Edge,
    Graph,
    Node,
    RawRef,
)
from .text import TfIdf

DEFAULT_MIN_SIMILARITY = 0.24
SECOND_MATCH_RATIO = 0.8   # a quote may support a second requirement this close to the best
MENTION_CONFIDENCE = 0.95


def _add(edges: dict[tuple[str, str], Edge], a: Node, b: Node, method: str, conf: float,
         evidence: str) -> None:
    if a.id == b.id or a.stage == b.stage:
        return
    src, dst = (a, b) if a.stage < b.stage else (b, a)
    key = (src.id, dst.id)
    cur = edges.get(key)
    new = Edge(src.id, dst.id, method, conf, evidence)
    if cur is None or (METHOD_RANK[method], -conf) < (METHOD_RANK[cur.method], -cur.confidence):
        edges[key] = new


def resolve(graph: Graph, ref: RawRef) -> Node | None:
    nodes = graph.nodes
    if ref.kind in ("id", "pr", "version"):
        return nodes.get(ref.target) or nodes.get(ref.target.upper())
    if ref.kind == "sha":
        hits = [n for n in nodes.values() if str(n.attrs.get("commit", "")).startswith(
            ref.target[:7]) and ref.target.startswith(str(n.attrs.get("commit", ""))[:7])]
        return hits[0] if len(hits) == 1 else None
    if ref.kind == "fileline":
        fname, _, line = ref.target.rpartition(":")
        want = int(line)
        cands = [n for n in nodes.values() if n.kind == QUOTE and (
            str(n.attrs.get("file", "")) == fname
            or str(n.attrs.get("file", "")).endswith("/" + fname)
            or PurePosixPath(str(n.attrs.get("file", ""))).name == PurePosixPath(fname).name)]
        best = None
        for n in cands:
            lo, hi = int(n.attrs.get("line_start", 0)), int(n.attrs.get("line_end", 0))
            dist = 0 if lo <= want <= hi else min(abs(want - lo), abs(want - hi))
            if dist <= 3 and (best is None or dist < best[0]):
                best = (dist, n)
        return best[1] if best else None
    return None


def link_refs(graph: Graph, refs: list[RawRef]) -> dict[tuple[str, str], Edge]:
    edges: dict[tuple[str, str], Edge] = {}
    prefixes = {m.group(1) for n in graph.nodes.values() if (m := KEY.fullmatch(n.id))}
    for ref in refs:
        src = graph.nodes.get(ref.node_id)
        if src is None:
            continue
        dst = resolve(graph, ref)
        if dst is None:
            m = KEY.fullmatch(ref.target)
            if ref.kind == "fileline" or (m and m.group(1) in prefixes):
                graph.dangling.append(ref)
            continue
        method = EXPLICIT if ref.explicit else MENTION
        conf = 1.0 if ref.explicit else MENTION_CONFIDENCE
        _add(edges, src, dst, method, conf, ref.where)
    return edges


def strip_refs(text: str) -> str:
    """Remove ids, PR numbers, SHAs and file pointers so they do not count as shared words."""
    for pat in (FILELINE, KEY, PR_REF, SHA):
        text = pat.sub(" ", text)
    return re.sub(r"\b(evidence|implements|closes|fixes|resolves|refs|covers|verifies)\b",
                  " ", text, flags=re.I)


def link_lexical(graph: Graph, edges: dict[tuple[str, str], Edge],
                 min_similarity: float = DEFAULT_MIN_SIMILARITY) -> None:
    docs = {n.id: strip_refs(f"{n.title}\n{n.text}") for n in graph.nodes.values()}
    tfidf = TfIdf(docs)
    reqs = graph.by_kind(REQUIREMENT)
    linked_up: dict[str, set[str]] = {}
    linked_down: dict[str, set[str]] = {}
    for (s, d) in edges:
        linked_up.setdefault(d, set()).add(graph.nodes[s].kind)
        linked_down.setdefault(s, set()).add(graph.nodes[d].kind)

    def best(node: Node, cands: list[Node]) -> list[tuple[Node, float]]:
        scored = sorted(((c, tfidf.cosine(node.id, c.id)) for c in cands),
                        key=lambda x: (-x[1], x[0].id))
        return [x for x in scored if x[1] >= min_similarity]

    def add(a: Node, b: Node, score: float) -> None:
        terms = ", ".join(tfidf.shared_terms(a.id, b.id))
        _add(edges, a, b, LEXICAL, round(score, 3), f"shared terms: {terms}")

    # Quotes -> requirements (research rarely carries ids).
    for q in graph.by_kind(QUOTE):
        if REQUIREMENT in linked_down.get(q.id, set()):
            continue
        hits = best(q, reqs)
        if hits:
            add(q, hits[0][0], hits[0][1])
            if len(hits) > 1 and hits[1][1] >= SECOND_MATCH_RATIO * hits[0][1]:
                add(q, hits[1][0], hits[1][1])
    # Requirements -> tickets with no requirement.
    for t in graph.by_kind(TICKET):
        if REQUIREMENT not in linked_up.get(t.id, set()):
            hits = best(t, reqs)
            if hits:
                add(hits[0][0], t, hits[0][1])
    # Tickets -> PRs with no ticket or requirement.
    tickets = graph.by_kind(TICKET)
    for p in graph.by_kind(PR):
        if not linked_up.get(p.id, set()) & {TICKET, REQUIREMENT}:
            hits = best(p, tickets)
            if hits:
                add(hits[0][0], p, hits[0][1])
    # Requirements -> tests with no upstream link at all.
    for t in graph.by_kind(TEST):
        if not linked_up.get(t.id):
            hits = best(t, reqs)
            if hits:
                add(hits[0][0], t, hits[0][1])


def build_edges(graph: Graph, refs: list[RawRef],
                min_similarity: float = DEFAULT_MIN_SIMILARITY, lexical: bool = True) -> None:
    edges = link_refs(graph, refs)
    if lexical:
        link_lexical(graph, edges, min_similarity)
    graph.edges = sorted(edges.values(), key=lambda e: (graph.nodes[e.src].stage, e.src, e.dst))
    graph.dangling.sort(key=lambda r: (r.where, r.target))

"""Core data model: nodes (stations), edges (links) and the graph.

A trace line runs through six stages, upstream to downstream:
quote -> requirement -> ticket -> pr -> test -> release.
Edges are always stored upstream -> downstream (by stage order).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

QUOTE, REQUIREMENT, TICKET, PR, TEST, RELEASE = (
    "quote", "requirement", "ticket", "pr", "test", "release")
STAGES: tuple[str, ...] = (QUOTE, REQUIREMENT, TICKET, PR, TEST, RELEASE)
STAGE_LABELS = {QUOTE: "Quote", REQUIREMENT: "Requirement", TICKET: "Ticket", PR: "PR",
                TEST: "Test", RELEASE: "Release"}
STAGE_INDEX = {s: i for i, s in enumerate(STAGES)}

# Link methods, strongest first.
EXPLICIT = "explicit"   # trailer / keyword: Implements:, Closes, Evidence:, file:line, @REQ-5
MENTION = "mention"     # an ID appears in the text
LEXICAL = "lexical"     # TF-IDF cosine similarity (inferred)
METHOD_RANK = {EXPLICIT: 0, MENTION: 1, LEXICAL: 2}


@dataclass
class Node:
    # canonical id: REQ-2, BD-142, #45, c:7c1e2f9, v2.4.0, Q:path:line, T:path::name
    id: str
    kind: str          # one of STAGES
    title: str         # short human title
    text: str = ""     # full text used for matching
    source: str = ""   # file:line (relative to the ingest root)
    url: str = ""
    attrs: dict[str, Any] = field(default_factory=dict)

    @property
    def stage(self) -> int:
        return STAGE_INDEX[self.kind]

    @property
    def label(self) -> str:
        """Short station label, e.g. 'BD-142', '#45', 'dana:9', 'v2.4.0'."""
        if self.kind == QUOTE:
            return str(self.attrs.get("short", self.id))
        if self.kind == TEST:
            return str(self.attrs.get("name", self.title))
        if self.id.startswith("c:"):
            return self.id[2:9]
        return self.id

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "label": self.label, "title": self.title,
                "text": self.text, "source": self.source, "url": self.url,
                "attrs": dict(sorted(self.attrs.items()))}


@dataclass
class Edge:
    src: str           # upstream node id
    dst: str           # downstream node id
    method: str        # EXPLICIT | MENTION | LEXICAL
    confidence: float  # 1.0 explicit, 0.95 mention, cosine for lexical
    evidence: str = "" # where the link was found, or the shared terms

    def to_dict(self) -> dict[str, Any]:
        return {"src": self.src, "dst": self.dst, "method": self.method,
                "confidence": round(self.confidence, 3), "evidence": self.evidence}


@dataclass
class RawRef:
    """A reference found while parsing, resolved to a node later by the linker."""
    node_id: str       # the node whose text contains the reference
    target: str        # raw reference text: 'BD-142', '#45', 'interview-03-dana.md:9', 'v2.4.0'
    kind: str          # 'id' | 'pr' | 'sha' | 'fileline' | 'version'
    explicit: bool
    where: str = ""    # file:line of the reference


@dataclass
class SourceFile:
    path: str
    parser: str
    nodes: int = 0


@dataclass
class Graph:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    sources: list[SourceFile] = field(default_factory=list)
    meta: dict[str, str] = field(default_factory=dict)
    dangling: list[RawRef] = field(default_factory=list)

    def add_node(self, node: Node) -> Node:
        """Add a node; if it exists, keep the first and merge missing fields."""
        cur = self.nodes.get(node.id)
        if cur is None:
            self.nodes[node.id] = node
            return node
        if not cur.text and node.text:
            cur.text = node.text
        if not cur.url and node.url:
            cur.url = node.url
        for k, v in node.attrs.items():
            cur.attrs.setdefault(k, v)
        return cur

    def edge_index(self) -> dict[tuple[str, str], Edge]:
        return {(e.src, e.dst): e for e in self.edges}

    def downstream(self) -> dict[str, list[Edge]]:
        out: dict[str, list[Edge]] = {}
        for e in self.edges:
            out.setdefault(e.src, []).append(e)
        return out

    def upstream(self) -> dict[str, list[Edge]]:
        out: dict[str, list[Edge]] = {}
        for e in self.edges:
            out.setdefault(e.dst, []).append(e)
        return out

    def by_kind(self, kind: str) -> list[Node]:
        return sorted((n for n in self.nodes.values() if n.kind == kind), key=sort_key)


def sort_key(node: Node) -> tuple[Any, ...]:
    """Natural order: REQ-2 before REQ-10, #9 before #45, v2.4.0 before v2.10.0."""
    parts: list[Any] = []
    for chunk in _split_digits(node.id):
        parts.append((0, int(chunk)) if chunk.isdigit() else (1, chunk))
    return (node.stage, tuple(parts))


def _split_digits(s: str) -> list[str]:
    out: list[str] = []
    cur = ""
    for ch in s:
        if cur and (ch.isdigit() != cur[-1].isdigit()):
            out.append(cur)
            cur = ""
        cur += ch
    if cur:
        out.append(cur)
    return out

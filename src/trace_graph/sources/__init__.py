"""Pluggable source parsers.

A source is a module-level object with ``name``, ``priority``, ``detect(rel, head)`` and
``parse(ctx, rel, text)``. ``parse`` returns the nodes it found and the raw references in
their text. Add a parser by writing a small module and appending it to ``SOURCES``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from ..ids import DEFAULT_REQ_PREFIXES, req_pattern
from ..models import Node, RawRef
from ..redact import Redactor


@dataclass
class Context:
    req_prefixes: tuple[str, ...] = DEFAULT_REQ_PREFIXES
    redactor: Redactor = field(default_factory=Redactor)

    def __post_init__(self) -> None:
        self.req_re = req_pattern(self.req_prefixes)

    def clean(self, text: str) -> str:
        return self.redactor.apply(text)


Parsed = tuple[list[Node], list[RawRef]]


@dataclass(frozen=True)
class Source:
    name: str
    priority: int  # lower runs first (richer sources first so their titles win)
    detect: Callable[[str, str], bool]
    parse: Callable[[Context, str, str], Parsed]


def _registry() -> list[Source]:
    from . import changelog, csvs, github, gitlog, markdown, testfiles, transcripts

    return sorted([github.SOURCE, csvs.SOURCE, changelog.SOURCE, gitlog.SOURCE,
                   testfiles.SOURCE, transcripts.SOURCE, markdown.SOURCE],
                  key=lambda s: s.priority)


SOURCES: list[Source] = []


def sources() -> list[Source]:
    if not SOURCES:
        SOURCES.extend(_registry())
    return SOURCES


def detect(rel: str, head: str) -> Source | None:
    for src in sources():
        if src.detect(rel, head):
            return src
    return None

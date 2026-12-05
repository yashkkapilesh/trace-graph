"""WebVTT / SRT transcripts: every participant cue becomes a quote.

Cues spoken by the interviewer (``Interviewer``, ``Moderator``, ``Host``, ``PM``...) are
skipped: trace-graph looks for what customers said.
"""

from __future__ import annotations

import re

from ..models import QUOTE, Node
from . import Context, Parsed, Source

_TIME = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3}\s*-->")
_VOICE = re.compile(r"^<v(?:\.[\w.]+)?\s+([^>]+)>(.*)$")
_PREFIX = re.compile(r"^([A-Z][\w .'-]{0,30}):\s+(.+)$")
INTERVIEWER = re.compile(r"^(interviewer|moderator|host|facilitator|pm|researcher|me|q)\b", re.I)


def detect(rel: str, head: str) -> bool:
    return rel.lower().endswith((".vtt", ".srt"))


def parse(ctx: Context, rel: str, text: str) -> Parsed:
    nodes: list[Node] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if not _TIME.search(lines[i]):
            i += 1
            continue
        stamp = lines[i].split("-->")[0].strip()
        j = i + 1
        buf: list[str] = []
        while j < len(lines) and lines[j].strip():
            buf.append(lines[j].strip())
            j += 1
        if buf:
            first = buf[0]
            speaker = ""
            if (m := _VOICE.match(first)) or (m := _PREFIX.match(first)):
                speaker, first = m.group(1).strip(), m.group(2)
            said = " ".join([first, *buf[1:]])
            said = re.sub(r"</?[^>]+>", "", said).strip()
            if not INTERVIEWER.match(speaker) and len(said.split()) >= 5:
                line = i + 2  # first text line of the cue
                who = ctx.clean(speaker) or "Speaker"
                clean = ctx.clean(said)
                nodes.append(Node(f"Q:{rel}:{line}", QUOTE, clean, clean, f"{rel}:{line}",
                                  attrs={"short": f"{who} L{line}", "speaker": who,
                                         "line_start": line, "line_end": j, "file": rel,
                                         "timestamp": stamp}))
        i = j
    return nodes, []


SOURCE = Source("transcript", 40, detect, parse)

"""Reference patterns: requirement ids, ticket keys, PR numbers, commit SHAs, versions, file:line.

References are only *candidates*: the linker resolves them against nodes that exist, so
look-alikes such as ``UTF-8`` never create links.
"""

from __future__ import annotations

import re

from .models import RawRef

DEFAULT_REQ_PREFIXES = ("REQ", "FR", "NFR", "BR", "US", "AC")

# Words that make a reference explicit when they appear on the same line before it.
EXPLICIT_WORDS = re.compile(
    r"\b(implements?|closes?|closed|fix(?:es|ed)?|resolves?|resolved|refs?|references?|"
    r"traces?|evidence|source|covers?|verifies|verified|relates?\s+to|part\s+of|"
    r"parent|blocks|see)\b\s*:?",
    re.I)

KEY = re.compile(r"(?<![A-Za-z0-9_-])([A-Z][A-Z0-9]{0,9})-(\d{1,6})(?![A-Za-z0-9-])")
PR_REF = re.compile(r"(?:(?<![\w&/])#|\bPR\s*#?|/pull/|/issues/)(\d{1,6})\b", re.I)
SHA = re.compile(r"(?<![0-9a-zA-Z])([0-9a-f]{7,40})(?![0-9a-zA-Z])")
VERSION = re.compile(r"(?<![\w.])v?(\d{1,4}\.\d{1,4}\.\d{1,4})(?![\w.]*\d)")
FILELINE = re.compile(r"([\w./-]+\.(?:md|markdown|txt|vtt|srt))(?::|#L)(\d{1,6})\b")


def req_pattern(prefixes: tuple[str, ...] = DEFAULT_REQ_PREFIXES) -> re.Pattern[str]:
    alt = "|".join(re.escape(p) for p in prefixes)
    return re.compile(rf"(?<![A-Za-z0-9_-])((?:{alt})-\d{{1,6}})(?![A-Za-z0-9-])")


def normalize_version(v: str) -> str:
    m = re.search(r"(\d{1,4}\.\d{1,4}\.\d{1,4})", v)
    return f"v{m.group(1)}" if m else ""


def find_refs(node_id: str, text: str, where: str = "", line_offset: int = 0) -> list[RawRef]:
    """Every candidate reference in ``text`` (line by line, so 'explicit' is per line)."""
    refs: list[RawRef] = []
    seen: set[tuple[str, str]] = set()
    base_file, _, base_line = where.rpartition(":")
    for i, line in enumerate(str(text).splitlines() or [""]):
        loc = where
        if base_file and base_line.isdigit():
            loc = f"{base_file}:{int(base_line) + i + line_offset}"
        explicit = bool(EXPLICIT_WORDS.search(line))
        found: list[tuple[str, str, int]] = []
        for m in FILELINE.finditer(line):
            found.append((f"{m.group(1)}:{m.group(2)}", "fileline", m.start()))
        for m in KEY.finditer(line):
            found.append((f"{m.group(1)}-{m.group(2)}", "id", m.start()))
        for m in PR_REF.finditer(line):
            found.append((f"#{int(m.group(1))}", "pr", m.start()))
        for m in SHA.finditer(line):
            if any(c.isalpha() for c in m.group(1)) and any(c.isdigit() for c in m.group(1)):
                found.append((m.group(1), "sha", m.start()))
        for m in VERSION.finditer(line):
            found.append((f"v{m.group(1)}", "version", m.start()))
        for target, kind, _pos in sorted(found, key=lambda f: f[2]):
            if (target, kind) in seen:
                continue
            seen.add((target, kind))
            # A file reference or a gherkin tag is explicit by construction.
            refs.append(RawRef(node_id, target, kind, explicit or kind == "fileline", loc))
    return refs

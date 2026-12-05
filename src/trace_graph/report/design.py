"""Family design tokens, fonts, text fitting and the words every surface shares.

Pure and deterministic: the same analysis always produces the same finding, context and
figures, on every surface.
"""

from __future__ import annotations

import base64
import re
from functools import lru_cache
from html import escape
from importlib import resources

from ..engine import Analysis

TOOL = "trace-graph"
REPO = "github.com/yashkkapilesh/trace-graph"

WINE = "#9D174D"          # signature field
WINE_DEEP = "#6B0F35"     # dark-mode field
INK = "#111111"
INK_2 = "#555555"
RULE = "#E4E4E4"
PAPER = "#FFFFFF"
ON_WINE_2 = "#F6D5E2"     # secondary text on the wine field (AA on WINE)
WINE_RULE = "#C2527D"     # fine rules on the wine field

SANS = ('"Schibsted Grotesk", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, '
        'sans-serif')
MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'

# Average advance widths in em, used to fit text without a layout engine.
SANS_EM = {400: 0.50, 500: 0.52, 600: 0.54, 700: 0.55, 800: 0.56, 900: 0.58}
MONO_EM = 0.6


def e(text: object) -> str:
    """Escape for HTML/SVG text and attributes."""
    return escape(str(text), quote=True)


# --------------------------------------------------------------------------- words


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def pct(value: float) -> int:
    return round(value)


def finding(a: Analysis) -> str:
    """The main finding: the title of every surface."""
    s = a.score
    if s.lines == 0:
        return "No requirements found to trace"
    if s.complete == s.lines:
        return ("The only feature traces from quote to release" if s.lines == 1
                else f"All {s.lines} features trace from quote to release")
    if s.complete == 0:
        return ("The only feature has gaps in its trace" if s.lines == 1
                else f"None of the {s.lines} features trace from quote to release")
    return f"{s.complete} of {s.lines} features trace from quote to release"


def hero(a: Analysis) -> str:
    s = a.score
    return f"{s.complete}/{s.lines}" if s.lines else "0"


def finding_tail(a: Analysis) -> str:
    """The finding without its leading count, for layouts that set the count large."""
    s = a.score
    if s.lines == 0:
        return "requirements found to trace"
    return "feature traces from quote to release" if s.lines == 1 and s.complete == 1 \
        else "features trace from quote to release"


def context(a: Analysis) -> str:
    """One or two plain sentences under the finding."""
    s = a.score
    if s.lines == 0:
        return (f"trace-graph read {plural(len(a.graph.sources), 'file', 'files')} but found no "
                "requirement ids (REQ-1, FR-2, NFR-3). Add ids to the spec, or pass "
                "--req-prefix for your own.")
    first = (f"{s.stations_present} of {s.stations_total} stations on the "
             f"{plural(s.lines, 'line', 'lines')} of \u201c{a.project}\u201d are linked.")
    kinds = [g.kind for g in a.gaps]
    parts = []
    for kind, words in (("no-evidence", ("feature has no customer evidence",
                                         "features have no customer evidence")),
                        ("untested", ("shipped untested", "shipped untested")),
                        ("not-built", ("is not built", "are not built")),
                        ("no-ticket", ("was never ticketed", "were never ticketed")),
                        ("unreleased", ("is not released", "are not released"))):
        n = kinds.count(kind)
        if n:
            parts.append(f"{n} {words[0] if n == 1 else words[1]}")
    if not parts:
        return first
    tail = ", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]
    return f"{first} {tail[0].upper()}{tail[1:]}."


def figures(a: Analysis) -> list[tuple[str, str, str]]:
    """(value, small suffix, label) for the inline key figures."""
    s = a.score
    return [
        (str(pct(s.traceability)), "%", "of stations linked"),
        (str(s.complete), f"/{s.lines}", "traced end to end"),
        (str(s.gaps), "", "gaps to close"),
        (str(s.inferred_links), f"/{s.links}", "links inferred by similarity"),
    ]


# --------------------------------------------------------------------------- text fitting


def truncate(text: str, max_chars: int) -> str:
    """Collapse whitespace and cut to ``max_chars`` with an ellipsis."""
    text = " ".join(str(text).split())
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    if max_chars == 1:
        return "…"
    return text[: max_chars - 1].rstrip() + "…"


def chars_for(width: float, size: float, weight: int = 400, mono: bool = False) -> int:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return max(1, int(width // (size * em)))


def text_width(text: str, size: float, weight: int = 400, mono: bool = False) -> float:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return len(text) * size * em


def wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    """Greedy word wrap into at most ``max_lines`` lines; overflow ends in an ellipsis."""
    lines: list[str] = []
    cur = ""
    for word in str(text).split():
        cand = f"{cur} {word}" if cur else word
        if len(cand) <= max_chars:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = word if len(word) <= max_chars else truncate(word, max_chars)
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = [*lines[: max_lines - 1], truncate(" ".join(lines[max_lines - 1:]), max_chars)]
    return lines or [""]


def fit_headline(text: str, width: float, sizes: tuple[int, ...], max_lines: int,
                 weight: int = 800) -> tuple[int, list[str]]:
    """The largest size at which ``text`` fits in ``max_lines`` lines of ``width`` px."""
    for size in sizes:
        lines = wrap(text, chars_for(width, size, weight), max_lines + 1)
        if len(lines) <= max_lines and not lines[-1].endswith("…"):
            return size, lines
    size = sizes[-1]
    return size, wrap(text, chars_for(width, size, weight), max_lines)


# --------------------------------------------------------------------------- fonts


@lru_cache(maxsize=4)
def _font_b64(name: str) -> str:
    data = resources.files("trace_graph").joinpath("assets", "fonts", name).read_bytes()
    return base64.b64encode(data).decode("ascii")


def font_face_css(mono: bool = True) -> str:
    """``@font-face`` rules with the bundled OFL fonts embedded as data URIs."""
    css = ("@font-face{font-family:\"Schibsted Grotesk\";font-style:normal;"
           "font-weight:400 900;font-display:swap;src:url(data:font/woff2;base64,"
           f"{_font_b64('schibsted-grotesk.woff2')}) format(\"woff2\")}}")
    if mono:
        css += ("@font-face{font-family:\"JetBrains Mono\";font-style:normal;"
                "font-weight:400 700;font-display:swap;src:url(data:font/woff2;base64,"
                f"{_font_b64('jetbrains-mono.woff2')}) format(\"woff2\")}}")
    return css


_CLAUSE = re.compile(r",\s|\s\(|\s(?:so that|that|which|with|sent|and keep|when)\s")


def short_title(title: str) -> str:
    """The first clause of a requirement: 'Export the filtered report as a CSV file'."""
    m = _CLAUSE.search(title)
    head = title[: m.start()] if m and m.start() >= 18 else title
    return head.rstrip(" .,;:")

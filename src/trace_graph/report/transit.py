"""The signature object: a transit line map of every trace line.

Each requirement is a line running through six stations (Quote, Requirement, Ticket, PR,
Test, Release). A station shared by neighbouring lines is drawn once as an interchange
capsule. A missing station is a dashed ring on a dashed track. A link inferred by text
similarity is drawn hollow, like a line still under construction.

The same geometry renders on paper (HTML report) and on the wine field (share card): only
the ``Paint`` changes. Paint values may be CSS ``var(...)`` because every colour is written
as an inline ``style``.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..engine import Analysis, Line
from ..models import REQUIREMENT, STAGE_LABELS, STAGES
from .design import MONO, SANS, chars_for, e, short_title, truncate


@dataclass(frozen=True)
class Paint:
    line: str           # track colour
    hollow: str         # the inside of an inferred (hollow) track
    station: str        # station fill
    station_ring: str   # station ring
    gap: str            # dashed track and ring for missing stations
    capsule: str        # interchange fill
    capsule_ring: str
    text: str
    text_2: str


@dataclass(frozen=True)
class Layout:
    x: float            # left edge of the map
    y: float            # top edge (header baseline sits at y + header_size)
    width: float
    label_w: float      # line-name column
    row_h: float
    header_size: int = 13
    name_size: int = 15
    title_size: int = 13
    station_labels: bool = True
    titles: bool = True
    track: float = 6
    radius: float = 8
    ring: float = 3.5
    max_lines: int = 0  # 0 = all
    mono_size: int = 13
    header_gap: float = 34  # header baseline to first row centre


def station_xs(lay: Layout) -> list[float]:
    left = lay.x + lay.label_w
    right = lay.x + lay.width - _right_pad(lay)
    step = (right - left) / (len(STAGES) - 1)
    return [left + i * step for i in range(len(STAGES))]


def _right_pad(lay: Layout) -> float:
    return max(lay.radius + 4, 52 if lay.station_labels else 24)


def height(n_lines: int, lay: Layout) -> float:
    shown = min(n_lines, lay.max_lines) if lay.max_lines else n_lines
    extra = lay.row_h * 0.6 if lay.max_lines and n_lines > lay.max_lines else 0
    return lay.header_size + lay.header_gap + lay.row_h * max(shown - 1, 0) + lay.row_h * 0.5 + \
        (22 if lay.station_labels else 8) + extra


def _station_label(a: Analysis, ids: list[str]) -> str:
    first = a.node(ids[0]).label
    return f"{first} +{len(ids) - 1}" if len(ids) > 1 else first


def render(a: Analysis, lay: Layout, paint: Paint, line_cls: str = "") -> str:
    """SVG elements (no root) for the transit map."""
    lines: list[Line] = a.lines
    hidden = 0
    if lay.max_lines and len(lines) > lay.max_lines:
        hidden = len(lines) - (lay.max_lines - 1)
        lines = lines[: lay.max_lines - 1]
    xs = station_xs(lay)
    step = xs[1] - xs[0]
    head_y = lay.y + lay.header_size
    y0 = head_y + lay.header_gap
    ys = [y0 + i * lay.row_h for i in range(len(lines))]
    out: list[str] = []

    # Column headers.
    for x, stage in zip(xs, STAGES, strict=False):
        out.append(f'<text x="{x:.1f}" y="{head_y:.1f}" text-anchor="middle" '
                   f'font-family=\'{SANS}\' font-size="{lay.header_size}" '
                   f'style="fill:{paint.text_2}">{STAGE_LABELS[stage]}</text>')

    # Interchanges: contiguous rows whose station holds the same set of nodes.
    capsules: dict[tuple[int, int], tuple[int, int]] = {}  # (stage, row) -> run (start, end)
    for si, stage in enumerate(STAGES):
        r = 0
        while r < len(lines):
            key = tuple(lines[r].stations[stage].nodes)
            end = r
            while key and end + 1 < len(lines) and tuple(lines[end + 1].stations[stage].nodes) \
                    == key:
                end += 1
            if end > r:
                for k in range(r, end + 1):
                    capsules[(si, k)] = (r, end)
            r = end + 1

    # Tracks first, then stations on top.
    for row, (ln, y) in enumerate(zip(lines, ys, strict=False)):
        present = [ln.stations[s].present for s in STAGES]
        inferred = [ln.stations[s].inferred for s in STAGES]
        for i in range(len(STAGES) - 1):
            x1, x2 = xs[i], xs[i + 1]
            if present[i] and present[i + 1]:
                # A segment is hollow when the station further from the requirement was
                # reached by a similarity link.
                hollow = inferred[i] if i == 0 else inferred[i + 1]
                out.append(_track(x1, y, x2, lay, paint, hollow))
            else:
                out.append(f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" '
                           f'style="stroke:{paint.gap};stroke-width:2;stroke-dasharray:3 6;'
                           f'stroke-linecap:round"/>')
        # Line name.
        name_x = lay.x
        if lay.titles:
            room = lay.label_w - 28
            title = truncate(short_title(ln.req.title), chars_for(room, lay.title_size))
            out.append(f'<text x="{name_x:.1f}" y="{y - 3:.1f}" font-family=\'{SANS}\' '
                       f'font-size="{lay.name_size}" font-weight="700" '
                       f'style="fill:{paint.text}">{e(ln.id)}</text>')
            out.append(f'<text x="{name_x:.1f}" y="{y + lay.title_size + 2:.1f}" '
                       f'font-family=\'{SANS}\' font-size="{lay.title_size}" '
                       f'style="fill:{paint.text_2}">{e(title)}</text>')
        else:
            out.append(f'<text x="{name_x:.1f}" y="{y + lay.name_size * 0.36:.1f}" '
                       f'font-family=\'{SANS}\' font-size="{lay.name_size}" font-weight="700" '
                       f'style="fill:{paint.text}">{e(ln.id)}</text>')
        _ = row

    label_chars = chars_for(step - 14, lay.mono_size, mono=True)
    drawn_caps: set[tuple[int, int, int]] = set()
    for row, (ln, y) in enumerate(zip(lines, ys, strict=False)):
        for si, stage in enumerate(STAGES):
            x = xs[si]
            st = ln.stations[stage]
            if not st.present:
                out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{lay.radius - 1:.1f}" '
                           f'style="fill:none;stroke:{paint.gap};stroke-width:2;'
                           f'stroke-dasharray:2.5 3.5"/>')
                continue
            run = capsules.get((si, row))
            if run:
                key = (si, run[0], run[1])
                if key in drawn_caps:
                    continue
                drawn_caps.add(key)
                top, bot = ys[run[0]], ys[run[1]]
                w = lay.radius * 2 + 4
                out.append(f'<rect x="{x - w / 2:.1f}" y="{top - w / 2:.1f}" width="{w:.1f}" '
                           f'height="{bot - top + w:.1f}" rx="{w / 2:.1f}" '
                           f'style="fill:{paint.capsule};stroke:{paint.capsule_ring};'
                           f'stroke-width:{lay.ring}"/>')
                if lay.station_labels:
                    out.append(_label(x, bot + w / 2 + lay.mono_size + 3,
                                      truncate(_station_label(a, st.nodes), label_chars),
                                      lay, paint))
                continue
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{lay.radius:.1f}" '
                       f'style="fill:{paint.station};stroke:{paint.station_ring};'
                       f'stroke-width:{lay.ring}"/>')
            if lay.station_labels and stage != REQUIREMENT:
                out.append(_label(x, y + lay.radius + lay.mono_size + 4,
                                  truncate(_station_label(a, st.nodes), label_chars), lay, paint))
    if hidden:
        y = (ys[-1] if ys else y0) + lay.row_h * 0.9
        out.append(f'<text x="{lay.x:.1f}" y="{y:.1f}" font-family=\'{SANS}\' '
                   f'font-size="{lay.title_size}" style="fill:{paint.text_2}">'
                   f'+ {hidden} more {"line" if hidden == 1 else "lines"} in the report</text>')
    cls = f' class="{line_cls}"' if line_cls else ""
    return f"<g{cls}>" + "".join(out) + "</g>"


def _track(x1: float, y: float, x2: float, lay: Layout, paint: Paint, hollow: bool) -> str:
    base = (f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" '
            f'style="stroke:{paint.line};stroke-width:{lay.track};stroke-linecap:butt"/>')
    if not hollow:
        return base
    inner = max(lay.track - 3.5, 1.5)
    return base + (f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" '
                   f'style="stroke:{paint.hollow};stroke-width:{inner};stroke-linecap:butt"/>')


def _label(x: float, y: float, text: str, lay: Layout, paint: Paint) -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" font-family=\'{MONO}\' '
            f'font-size="{lay.mono_size}" style="fill:{paint.text_2}">{e(text)}</text>')

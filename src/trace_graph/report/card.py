"""SVG share card (1200x630): the finding on the left, the transit map on the wine field.

Self-contained: the bundled OFL font is embedded as a data URI, there are no external
images, and every string from the inputs is escaped and fitted with an ellipsis.
"""

from __future__ import annotations

from ..engine import Analysis
from . import transit
from .design import (
    ON_WINE_2,
    REPO,
    SANS,
    TOOL,
    WINE,
    WINE_RULE,
    chars_for,
    e,
    finding,
    finding_tail,
    fit_headline,
    font_face_css,
    hero,
    pct,
    truncate,
)

W, H, M = 1200, 630, 64
LEFT_W = 480
MAP_X, MAP_W = 596, 536

ON_WINE = transit.Paint(
    line="#FFFFFF", hollow=WINE, station=WINE, station_ring="#FFFFFF",
    gap="rgba(255,255,255,.55)", capsule=WINE, capsule_ring="#FFFFFF",
    text="#FFFFFF", text_2=ON_WINE_2)


def _figure(x: float, value: str, label: str) -> str:
    return (f'<text x="{x}" y="482" font-size="44" font-weight="800" fill="#FFFFFF" '
            f'letter-spacing="-0.5" style="font-variant-numeric:tabular-nums">{e(value)}</text>'
            f'<text x="{x}" y="510" font-size="20" fill="{ON_WINE_2}">{e(label)}</text>')


def render_svg(a: Analysis) -> str:
    s = a.score
    project = truncate(a.project, chars_for(LEFT_W, 26, 700))
    big = hero(a)
    size, lines = fit_headline(finding_tail(a), LEFT_W, (56, 52, 48, 44), 2)
    head_y = 336
    headline = "".join(
        f'<text x="{M}" y="{head_y + i * (size + 2)}" font-size="{size}" font-weight="800" '
        f'fill="#FFFFFF" letter-spacing="-1">{e(line)}</text>' for i, line in enumerate(lines))
    figs = [(f"{pct(s.traceability)}%", "stations linked"), (str(s.gaps), "gaps to close")]
    figures = "".join(_figure(M + i * 216, v, lab) for i, (v, lab) in enumerate(figs))
    rule = (f'<line x1="{M + 216 - 28}" y1="444" x2="{M + 216 - 28}" y2="516" '
            f'stroke="{WINE_RULE}" stroke-width="1.5"/>')
    n = len(a.lines)
    row_h = 46.0 if n <= 8 else max(30.0, 368.0 / max(n - 1, 1))
    lay = transit.Layout(x=MAP_X, y=85, width=MAP_W, label_w=74, row_h=min(row_h, 52),
                         header_size=16, name_size=18, station_labels=False, titles=False,
                         track=6, radius=8, ring=3.5, max_lines=9, header_gap=40)
    picture = transit.render(a, lay, ON_WINE)
    label = f"{finding(a)}: {a.project}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{e(label)}">
<title>{e(label)}</title>
<style>{font_face_css(mono=False)}</style>
<rect width="{W}" height="{H}" fill="{WINE}"/>
<g font-family='{SANS}'>
<text x="{M}" y="100" font-size="26" font-weight="700" fill="#FFFFFF">{e(project)}</text>
<text x="{M}" y="270" font-size="150" font-weight="900" fill="#FFFFFF" letter-spacing="-5" style="font-variant-numeric:tabular-nums">{e(big)}</text>
{headline}
{rule}
{figures}
<text x="{M}" y="{H - M + 8}" font-size="20" fill="#FFFFFF"><tspan font-weight="700">{TOOL}</tspan><tspan dx="16" fill="{ON_WINE_2}">Part of the PM tools family</tspan><tspan dx="16" fill="{ON_WINE_2}">{REPO}</tspan></text>
</g>
{picture}
</svg>
"""

"""Self-contained HTML report (no JavaScript, strict CSP).

Layout: a wine band with the finding, one sentence of context and the key figures; the
transit line map of every requirement (strips on narrow screens); the gaps to close grouped
by meaning; the provenance of each line as a vertical line diagram; a station-by-station
table; the links inferred by similarity (for audit); the sources read; the family footer.
"""

from __future__ import annotations

from .. import __version__
from ..badge import badge_markdown
from ..engine import GAP_KINDS, GAP_ORDER, Analysis, Gap, Line, link_between
from ..models import LEXICAL, QUOTE, REQUIREMENT, STAGE_LABELS, STAGES, Node
from . import transit
from .design import (
    MONO,
    ON_WINE_2,
    REPO,
    SANS,
    TOOL,
    WINE,
    WINE_DEEP,
    WINE_RULE,
    context,
    e,
    figures,
    finding,
    font_face_css,
    plural,
    short_title,
)
from .presentation import enhance_report

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:"
MAP_W = 1120

LIGHT = {
    "paper": "#FFFFFF", "ink": "#111111", "ink-2": "#555555", "rule": "#E4E4E4",
    "panel": "#FAF7F8", "focus": "#111111",
    "field": WINE, "field-ink": "#FFFFFF", "field-ink-2": ON_WINE_2, "field-rule": WINE_RULE,
    "line": WINE, "hollow": "#FFFFFF", "station": "#FFFFFF", "ring": WINE,
    "capsule": "#FFFFFF", "capsule-ring": "#111111", "gap": "#8C8C8C", "accent": WINE,
}
DARK = {
    "paper": "#121212", "ink": "#F2F2F2", "ink-2": "#B8B8B8", "rule": "#2E2E2E",
    "panel": "#1A1718", "focus": "#F2F2F2",
    "field": WINE_DEEP, "field-ink": "#FFFFFF", "field-ink-2": "#F2C9D9",
    "field-rule": "#9A3A63",
    "line": "#E0538A", "hollow": "#121212", "station": "#121212", "ring": "#E0538A",
    "capsule": "#121212", "capsule-ring": "#F2F2F2", "gap": "#767676", "accent": "#F07AA6",
}
PAINT = transit.Paint(
    line="var(--line)", hollow="var(--hollow)", station="var(--station)",
    station_ring="var(--ring)", gap="var(--gap)", capsule="var(--capsule)",
    capsule_ring="var(--capsule-ring)", text="var(--ink)", text_2="var(--ink-2)")

METHOD_WORDS = {"explicit": "linked by id", "mention": "id mentioned", "lexical": "inferred"}


def _vars(tokens: dict[str, str]) -> str:
    return ";".join(f"--{k}:{v}" for k, v in tokens.items())


def _css() -> str:
    dark = _vars(DARK)
    return font_face_css() + f"""
:root{{{_vars(LIGHT)};color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark};color-scheme:dark}}}}
:root[data-theme=dark]{{{dark};color-scheme:dark}}
*,*::before,*::after{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
body{{margin:0;background:var(--paper);color:var(--ink);font:400 16px/1.55 {SANS};
-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-underline-offset:3px;text-decoration-thickness:1px}}
a:focus-visible,summary:focus-visible{{outline:2px solid var(--focus);outline-offset:2px}}
.mono,code,pre{{font-family:{MONO};font-size:13px}}
.wrap{{width:min(1120px,100% - 2*max(5vw,16px));margin-inline:auto}}
.skip{{position:absolute;left:-9999px}}.skip:focus{{left:16px;top:16px;background:var(--paper);
padding:8px 12px;z-index:9}}
h1,h2,h3{{margin:0}}
h2{{font-size:24px;line-height:1.25;font-weight:700;letter-spacing:-.01em}}
h3{{font-size:16px;line-height:1.4;font-weight:700}}
p{{margin:0}}
.small{{font-size:13px;line-height:1.5;color:var(--ink-2)}}
.num{{font-variant-numeric:tabular-nums}}

/* The band: finding, context and the key figures on the wine field. */
.band{{background:var(--field);color:var(--field-ink);padding:48px 0 28px}}
.meta{{font-size:13px;color:var(--field-ink-2);overflow-wrap:anywhere}}
h1{{font-size:52px;line-height:1.05;letter-spacing:-.02em;font-weight:800;margin:12px 0 16px;
max-width:22ch;text-wrap:balance}}
.context{{max-width:60ch;padding-bottom:20px}}
.lede{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,460px);gap:32px 64px;
align-items:end}}
.figures{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 32px;margin:0;
padding:0}}
.figures div{{padding-bottom:20px}}
.figures div{{display:flex;flex-direction:column-reverse;justify-content:flex-end;
padding:16px 0 0;border-top:1px solid var(--field-rule);min-width:0}}
.figures dd{{margin:0;font-size:52px;line-height:1;font-weight:800;letter-spacing:-.02em;
font-variant-numeric:tabular-nums}}
.figures dd small{{font-size:24px;font-weight:700;letter-spacing:0}}
.figures dt{{font-size:13px;color:var(--field-ink-2);margin-top:8px}}

/* The picture: the line map. */
.picture{{padding:40px 0 0}}
.map svg{{display:block;width:100%;height:auto;overflow:visible}}
.legend{{display:flex;flex-wrap:wrap;gap:8px 32px;margin:24px 0 0;padding:16px 0 0;
border-top:1px solid var(--rule);list-style:none;font-size:13px;color:var(--ink-2)}}
.legend li{{display:flex;align-items:center;gap:10px}}
.legend svg{{flex:0 0 auto}}
.strips{{display:none;list-style:none;margin:0;padding:0}}
.strips li{{padding:14px 0 12px;border-top:1px solid var(--rule);min-width:0}}
.strips li:last-child{{border-bottom:1px solid var(--rule)}}
.strips b{{font-weight:700}}
.strips .t{{color:var(--ink-2);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.strips svg{{display:block;width:100%;max-width:520px;height:auto;margin-top:8px}}
.strips .miss{{font-size:13px;color:var(--ink-2);margin-top:4px}}
.stagenote{{display:none;font-size:13px;color:var(--ink-2);margin:0 0 8px}}

/* Details on white. */
main section{{padding:72px 0 0}}
.lead{{max-width:70ch;margin-top:8px;color:var(--ink-2)}}
.group{{margin-top:32px}}
.group h3 span{{font-weight:400;color:var(--ink-2)}}
.group .fix{{max-width:70ch;margin-top:4px;color:var(--ink-2)}}
.group .fix b{{color:var(--ink);font-weight:600}}
.gaps{{list-style:none;margin:12px 0 0;padding:0}}
.gaps li{{display:grid;grid-template-columns:120px minmax(0,1fr);column-gap:24px;padding:14px 0;
border-top:1px solid var(--rule)}}
.gaps li:last-child{{border-bottom:1px solid var(--rule)}}
.gaps .ref{{font-weight:600;padding-top:2px;overflow-wrap:anywhere}}
.gaps .msg{{max-width:72ch;overflow-wrap:anywhere}}
.gaps .src{{display:block;margin-top:2px;color:var(--ink-2);font-size:13px;overflow-wrap:anywhere}}
.empty{{margin-top:16px;max-width:70ch}}

/* Provenance: each line as a vertical line diagram. */
.prov{{margin-top:24px;border-top:1px solid var(--rule)}}
.prov details{{border-bottom:1px solid var(--rule)}}
.prov summary{{display:grid;grid-template-columns:72px minmax(0,1fr) auto;gap:16px;
align-items:baseline;padding:16px 0;cursor:pointer;list-style:none;min-height:44px}}
.prov summary::-webkit-details-marker{{display:none}}
.prov summary:hover .st{{text-decoration:underline}}
.prov summary b{{font-weight:700}}
.prov summary .st{{min-width:0}}
.prov summary .n{{font-size:13px;color:var(--ink-2);white-space:nowrap}}
.prov summary .n::after{{content:"";display:inline-block;width:7px;height:7px;margin-left:12px;
border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;
transform:translateY(-3px) rotate(45deg)}}
.prov details[open] summary .n::after{{transform:translateY(0) rotate(-135deg)}}
.stops{{list-style:none;margin:0 0 24px;padding:0 0 0 88px;position:relative}}
.stops li{{position:relative;padding:0 0 18px 32px;min-width:0}}
.stops li::before{{content:"";position:absolute;left:5px;top:12px;bottom:-12px;width:6px;
background:var(--line)}}
.stops li:last-child::before{{display:none}}
.stops li.inf::before{{background:linear-gradient(90deg,var(--line) 0 1.75px,transparent 1.75px
4.25px,var(--line) 4.25px)}}
.stops li.gapnext::before{{width:0;left:7px;border-left:2px dashed var(--gap);background:none}}
.stops li::after{{content:"";position:absolute;left:0;top:5px;width:16px;height:16px;
border-radius:50%;background:var(--station);border:3.5px solid var(--ring)}}
.stops li.miss::after{{border:2px dashed var(--gap)}}
.stops .stage{{font-size:13px;color:var(--ink-2)}}
.stops .what{{max-width:72ch;overflow-wrap:anywhere}}
.stops .what .mono{{font-weight:600}}
.stops .q{{max-width:68ch}}
.stops .src{{display:block;font-size:13px;color:var(--ink-2);overflow-wrap:anywhere}}
.stops .miss .what{{color:var(--ink-2)}}

.scroll{{overflow-x:auto;margin-top:24px}}
table{{border-collapse:collapse;width:100%;font-size:13px;line-height:1.45}}
th,td{{text-align:left;padding:10px 16px 10px 0;border-bottom:1px solid var(--rule);
vertical-align:top}}
th{{font-weight:600;color:var(--ink-2);border-bottom-color:var(--ink)}}
td.num,th.num{{text-align:right;font-variant-numeric:tabular-nums;padding-right:0}}
td .none{{color:var(--ink-2)}}
td.req{{min-width:22ch}}
td.req b{{display:block;font-size:13px}}
td .sub{{display:block;color:var(--ink-2)}}
td.mono{{min-width:9ch}}
table.wide{{min-width:820px}}
.snippet{{display:block;margin-top:16px;padding:12px 16px;background:var(--panel);
border:1px solid var(--rule);overflow-x:auto;white-space:pre}}

footer{{margin-top:96px;padding:24px 0 48px;border-top:1px solid var(--rule)}}
.lockup{{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;align-items:baseline}}
.lockup b{{font-weight:700}}
.lockup a{{color:var(--ink-2)}}
footer .small{{margin-top:8px;max-width:72ch}}

@media (max-width:900px){{
 .map,.legend{{display:none}}
 .strips,.stagenote{{display:block}}
 .strips li{{min-width:0}}
 .lede{{grid-template-columns:minmax(0,1fr);gap:8px}}
 .figures{{gap:0 24px;max-width:560px}}
}}
@media (min-width:600px) and (max-width:900px){{
 .strips{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:32px}}
 .strips li:nth-last-child(2):nth-child(odd){{border-bottom:1px solid var(--rule)}}
}}
@media (max-width:560px){{
 .band{{padding:40px 0 32px}}
 h1{{font-size:44px}}
 .figures dd{{font-size:44px}}
 .figures{{margin-top:24px}}
 .gaps li{{grid-template-columns:minmax(0,1fr);row-gap:2px}}
 .prov summary{{grid-template-columns:minmax(0,1fr) auto}}
 .prov summary b{{grid-column:1/-1;margin-bottom:-12px}}
 .stops{{padding-left:0}}
}}
@media (prefers-reduced-motion:no-preference){{.prov summary .n::after{{transition:transform .15s}}}}
@media print{{.band{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.prov details{{display:block}}}}
"""


# --------------------------------------------------------------------------- the picture


def _map(a: Analysis) -> str:
    n = len(a.lines)
    lay = transit.Layout(x=0, y=0, width=MAP_W, label_w=300, row_h=66, header_size=13,
                         name_size=15, title_size=13, station_labels=True, titles=True,
                         track=6, radius=8, ring=3.5, header_gap=36)
    h = transit.height(n, lay)
    body = transit.render(a, lay, PAINT)
    label = f"Line map: {finding(a)}"
    return (f'<div class="map"><svg viewBox="0 -2 {MAP_W} {h + 4:.0f}" role="img" '
            f'aria-label="{e(label)}">{body}</svg></div>')


def _strip_svg(ln: Line) -> str:
    """A 6-station strip for narrow screens."""
    w, pad, y = 360, 10, 14
    xs = [pad + i * (w - 2 * pad) / 5 for i in range(6)]
    out = []
    for i in range(5):
        a_, b_ = ln.stations[STAGES[i]], ln.stations[STAGES[i + 1]]
        if a_.present and b_.present:
            hollow = a_.inferred if i == 0 else b_.inferred
            out.append(f'<line x1="{xs[i]:.1f}" y1="{y}" x2="{xs[i + 1]:.1f}" y2="{y}" '
                       'style="stroke:var(--line);stroke-width:6"/>')
            if hollow:
                out.append(f'<line x1="{xs[i]:.1f}" y1="{y}" x2="{xs[i + 1]:.1f}" y2="{y}" '
                           'style="stroke:var(--hollow);stroke-width:2.5"/>')
        else:
            out.append(f'<line x1="{xs[i]:.1f}" y1="{y}" x2="{xs[i + 1]:.1f}" y2="{y}" '
                       'style="stroke:var(--gap);stroke-width:2;stroke-dasharray:3 6;'
                       'stroke-linecap:round"/>')
    for i, s in enumerate(STAGES):
        if ln.stations[s].present:
            out.append(f'<circle cx="{xs[i]:.1f}" cy="{y}" r="7" style="fill:var(--station);'
                       'stroke:var(--ring);stroke-width:3.5"/>')
        else:
            out.append(f'<circle cx="{xs[i]:.1f}" cy="{y}" r="6" style="fill:none;'
                       'stroke:var(--gap);stroke-width:2;stroke-dasharray:2.5 3.5"/>')
    return (f'<svg viewBox="0 0 {w} 28" aria-hidden="true">' + "".join(out) + "</svg>")


def _strips(a: Analysis) -> str:
    items = []
    for ln in a.lines:
        miss = ln.missing
        note = ("All six stations linked" if not miss else
                "Missing: " + ", ".join(STAGE_LABELS[s].lower() if s != "pr" else "PR"
                                        for s in miss))
        items.append(f'<li><div class="t"><b>{e(ln.id)}</b> {e(short_title(ln.req.title))}</div>'
                     f'{_strip_svg(ln)}<p class="miss">{e(note)}</p></li>')
    return ('<p class="stagenote">Stations left to right: quote, requirement, ticket, PR, test, '
            f'release.</p><ul class="strips">{"".join(items)}</ul>')


def _legend() -> str:
    def glyph(inner: str) -> str:
        return f'<svg width="56" height="20" viewBox="0 0 56 20" aria-hidden="true">{inner}</svg>'

    solid = glyph('<line x1="2" y1="10" x2="54" y2="10" style="stroke:var(--line);'
                  'stroke-width:6"/><circle cx="28" cy="10" r="6" style="fill:var(--station);'
                  'stroke:var(--ring);stroke-width:3"/>')
    hollow = glyph('<line x1="2" y1="10" x2="54" y2="10" style="stroke:var(--line);'
                   'stroke-width:6"/><line x1="2" y1="10" x2="54" y2="10" '
                   'style="stroke:var(--hollow);stroke-width:2.5"/>')
    dashed = glyph('<line x1="2" y1="10" x2="54" y2="10" style="stroke:var(--gap);'
                   'stroke-width:2;stroke-dasharray:3 6;stroke-linecap:round"/><circle cx="28" '
                   'cy="10" r="6" style="fill:var(--paper);stroke:var(--gap);stroke-width:2;'
                   'stroke-dasharray:2.5 3.5"/>')
    capsule = ('<svg width="56" height="28" viewBox="0 0 56 28" aria-hidden="true">'
               '<line x1="2" y1="7" x2="54" y2="7" style="stroke:var(--line);stroke-width:5"/>'
               '<line x1="2" y1="21" x2="54" y2="21" style="stroke:var(--line);stroke-width:5"/>'
               '<rect x="21" y="1.5" width="14" height="25" rx="7" style="fill:var(--capsule);'
               'stroke:var(--capsule-ring);stroke-width:2.5"/></svg>')
    items = [(solid, "Linked by an id or a trailer"),
             (hollow, "Inferred by text similarity"),
             (dashed, "Missing station"),
             (capsule, "Interchange: shared by neighbouring lines")]
    return '<ul class="legend">' + "".join(f"<li>{g}<span>{t}</span></li>"
                                           for g, t in items) + "</ul>"


# --------------------------------------------------------------------------- details


def _gaps(a: Analysis) -> str:
    if not a.gaps:
        return ('<p class="empty">No gaps. Every requirement has a quote, a ticket, a PR, a test '
                'and a release, and nothing was built without a requirement.</p>')
    by_kind: dict[str, list[Gap]] = {}
    for g in a.gaps:
        by_kind.setdefault(g.kind, []).append(g)
    out = []
    for kind in GAP_ORDER:
        items = by_kind.get(kind)
        if not items:
            continue
        title, fix = GAP_KINDS[kind]
        lis = []
        for g in items:
            node = a.graph.nodes.get(g.node)
            ref = node.label if node else g.node
            hint = f" {e(g.hint[0].upper() + g.hint[1:])}." if g.hint else ""
            src = f'<span class="src mono">{e(g.source)}</span>' if g.source else ""
            lis.append(f'<li><span class="ref mono">{e(ref)}</span><span class="msg">'
                       f'{e(g.short_message(ref))}{hint}{src}</span></li>')
        out.append(f'<div class="group"><h3>{e(title)} <span class="num">{len(items)}</span></h3>'
                   f'<p class="fix"><b>Fix:</b> {e(fix)}</p><ul class="gaps">{"".join(lis)}</ul>'
                   "</div>")
    return "".join(out)


def _link_words(a: Analysis, up: str, down: str) -> str:
    link = link_between(a.graph, up, down)
    if not link:
        return ""
    method, conf = link
    if method == LEXICAL:
        return f"inferred, similarity {conf:.2f}"
    return METHOD_WORDS.get(method, method)


def _stop_what(a: Analysis, ln: Line, stage: str, ids: list[str]) -> str:
    parts = []
    for nid in ids:
        n = a.node(nid)
        how = ""
        if stage == QUOTE:
            how = _link_words(a, nid, ln.id)
        elif stage != REQUIREMENT:
            how = _via(a, ln, n)
        src = e(n.source) + (f" · {e(how)}" if how else "")
        if stage == QUOTE:
            speaker = e(n.attrs.get("speaker", ""))
            parts.append(f'<p class="q">“{e(n.title)}”</p><span class="src">{speaker}, '
                         f'<span class="mono">{src}</span></span>')
        else:
            if n.title.startswith(n.label):
                label, title = e(n.label), e(n.title[len(n.label):])
            else:
                label, title = e(n.label), f" {e(n.title)}" if n.title != n.label else ""
            parts.append(f'<span class="mono">{label}</span>{title}'
                         f'<span class="src mono">{src}</span>')
    return "".join(f"<div>{p}</div>" for p in parts)


def _via(a: Analysis, ln: Line, n: Node) -> str:
    """How a downstream node joins the line: the strongest link from anything upstream on it."""
    best = ""
    for st in STAGES:
        for up in ln.stations[st].nodes:
            if up == n.id:
                continue
            words = _link_words(a, up, n.id)
            better = not best or (best.startswith("inferred")
                                  and not words.startswith("inferred"))
            if words and a.node(up).stage < n.stage and better:
                best = f"{words} from {a.node(up).label}"
    return best


def _provenance(a: Analysis) -> str:
    out = []
    for k, ln in enumerate(a.lines):
        stops = []
        for i, s in enumerate(STAGES):
            st = ln.stations[s]
            nxt = ln.stations[STAGES[i + 1]] if i + 1 < len(STAGES) else None
            cls = []
            if not st.present:
                cls.append("miss")
            if nxt is not None and (not st.present or not nxt.present):
                cls.append("gapnext")
            elif nxt is not None and (nxt.inferred if i else st.inferred):
                cls.append("inf")
            what = (_stop_what(a, ln, s, st.nodes) if st.present
                    else f"<div>No {STAGE_LABELS[s].lower() if s != 'pr' else 'PR'} linked</div>")
            c = f' class="{" ".join(cls)}"' if cls else ""
            stops.append(f'<li{c}><div class="stage">{STAGE_LABELS[s]}</div>'
                         f'<div class="what">{what}</div></li>')
        is_open = " open" if k == 0 else ""
        out.append(f'<details{is_open}><summary><b class="mono">{e(ln.id)}</b>'
                   f'<span class="st">{e(ln.req.title)}</span>'
                   f'<span class="n num">{ln.present} of 6 stations</span></summary>'
                   f'<ol class="stops">{"".join(stops)}</ol></details>')
    return f'<div class="prov">{"".join(out)}</div>'


def _table(a: Analysis) -> str:
    head = "".join(f"<th>{STAGE_LABELS[s]}</th>" for s in STAGES if s != REQUIREMENT)
    rows = []
    for ln in a.lines:
        cells = []
        for s in STAGES:
            if s == REQUIREMENT:
                continue
            ids = ln.stations[s].nodes
            if ids:
                labels = "<br>".join(e(a.node(i).label).replace("_", "_<wbr>")
                                     for i in ids[:3])
                more = f"<br>+{len(ids) - 3} more" if len(ids) > 3 else ""
                cells.append(f'<td class="mono">{labels}{more}</td>')
            else:
                cells.append('<td><span class="none">missing</span></td>')
        rows.append(f'<tr><td class="req"><b class="mono">{e(ln.id)}</b>'
                    f'<span class="sub">{e(ln.req.title)}</span></td>{"".join(cells)}'
                    f'<td class="num">{ln.present}/6</td></tr>')
    return (f'<div class="scroll"><table class="wide"><thead><tr><th>Requirement</th>{head}'
            f'<th class="num">Stations</th></tr></thead><tbody>{"".join(rows)}</tbody>'
            "</table></div>")


def _inferred(a: Analysis) -> str:
    rows = []
    for edge in a.graph.edges:
        if edge.method != LEXICAL:
            continue
        s, d = a.node(edge.src), a.node(edge.dst)
        terms = edge.evidence.replace("shared terms: ", "")
        rows.append(f'<tr><td class="mono">{e(s.label)}</td><td class="mono">{e(d.label)}</td>'
                    f'<td class="num">{edge.confidence:.2f}</td><td>{e(terms)}</td></tr>')
    if not rows:
        return '<p class="empty">Every link came from an id. Nothing was inferred.</p>'
    return ('<div class="scroll"><table><thead><tr><th>From</th><th>To</th>'
            '<th class="num">Similarity</th><th>Shared terms</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def _sources(a: Analysis) -> str:
    rows = "".join(f'<tr><td class="mono">{e(s.path)}</td><td>{e(s.parser)}</td>'
                   f'<td class="num">{s.nodes}</td></tr>' for s in a.graph.sources)
    return ('<div class="scroll"><table><thead><tr><th>File</th><th>Read as</th>'
            f'<th class="num">Items</th></tr></thead><tbody>{rows}</tbody></table></div>')


# --------------------------------------------------------------------------- page


@enhance_report
def render_html(a: Analysis) -> str:
    s = a.score
    title = finding(a)
    figs = "".join(f'<div><dt>{e(label)}</dt><dd>{e(v)}<small>{e(sm)}</small></dd></div>'
                   for v, sm, label in figures(a))
    nsrc = len(a.graph.sources)
    meta = (f"Traceability of {e(a.project)}: {plural(nsrc, 'file', 'files')} read, "
            f"{plural(s.nodes, 'item', 'items')}, {plural(s.links, 'link', 'links')}")
    threshold = a.graph.meta.get("min_similarity", "0.24")
    inferred_lead = (f"Research rarely carries ids, so trace-graph links some items by TF-IDF "
                     f"cosine similarity (threshold {e(threshold)}). Check these before you rely "
                     "on them; an id in the text always wins.")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="color-scheme" content="light dark">
<meta name="generator" content="trace-graph {__version__}">
<title>{e(title)}: {e(a.project)}</title>
<style>{_css()}</style>
</head>
<body>
<a class="skip" href="#gaps">Skip to the gaps</a>
<header class="band">
<div class="wrap">
<div class="lede">
<div>
<p class="meta">{meta}</p>
<h1>{e(title)}</h1>
<p class="context">{e(context(a))}</p>
</div>
<dl class="figures">{figs}</dl>
</div>
</div>
</header>
<main>
<div class="wrap picture">
{_map(a) if a.lines else ""}
{_legend() if a.lines else ""}
{_strips(a) if a.lines else ""}
</div>
<div class="wrap">
<section id="gaps" aria-labelledby="h-gaps">
<h2 id="h-gaps">Gaps to close</h2>
<p class="lead">Grouped by what is missing, in the order a reviewer should close them. Ids and
line numbers point at your own files.</p>
{_gaps(a)}
</section>
<section aria-labelledby="h-prov">
<h2 id="h-prov">Why each feature exists</h2>
<p class="lead">Every line from the customer quote to the release, with the file each station
came from and how it was linked. The same answer as <code>trace-graph why REQ-2</code>.</p>
{_provenance(a)}
</section>
<section aria-labelledby="h-table">
<h2 id="h-table">Station by station</h2>
{_table(a)}
</section>
<section aria-labelledby="h-inf">
<h2 id="h-inf">Links inferred by similarity</h2>
<p class="lead">{inferred_lead}</p>
{_inferred(a)}
</section>
<section aria-labelledby="h-src">
<h2 id="h-src">Sources read</h2>
{_sources(a)}
<p class="lead">Badge for your README or spec:</p>
<code class="snippet">{e(badge_markdown(s.traceability))}</code>
</section>
</div>
</main>
<footer>
<div class="wrap">
<p class="lockup"><b>{TOOL}</b><span>Part of the PM tools family</span><a href="https://{REPO}">{REPO}</a></p>
<p class="small">Generated locally by trace-graph {__version__}. No network calls, no
JavaScript; links come from ids in your files, plus similarity where noted.</p>
</div>
</footer>
</body>
</html>
"""

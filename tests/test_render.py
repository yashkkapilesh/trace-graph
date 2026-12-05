import json
import re

from helpers import example, write
from trace_graph.badge import badge_url, color_for
from trace_graph.engine import analyze, build_graph
from trace_graph.report.card import render_svg
from trace_graph.report.design import (
    context,
    finding,
    fit_headline,
    short_title,
    truncate,
    wrap,
)
from trace_graph.report.html import CSP, render_html
from trace_graph.report.markdown import render_markdown
from trace_graph.report.text import render_text

EVIL = '<script>alert("x")</script>'


def evil_analysis(tmp_path):
    files = {
        "spec.md": f"# PRD: {EVIL}\n\n- **REQ-1** Export {EVIL} as CSV & more\n",
        "notes.md": f"# Interview 01: Eve, x\n\n> \"I need the CSV export {EVIL} every week.\"\n",
        "issues.csv": f'ID,Title,Description\nX-1,"{EVIL}",REQ-1\n',
    }
    return analyze(build_graph([write(tmp_path, files)]))


def test_finding_and_context_words():
    a = example()
    assert finding(a) == "4 of 9 features trace from quote to release"
    assert "43 of 54 stations" in context(a)
    assert "2 features have no customer evidence" in context(a)


def test_truncate_wrap_and_fit():
    assert truncate("a  b   c", 10) == "a b c"
    assert truncate("abcdefghij", 5) == "abcd…"
    lines = wrap("one two three four five six", 9, 2)
    assert len(lines) == 2 and lines[-1].endswith("…")
    size, lines = fit_headline("features trace from quote to release", 480, (56, 52, 48, 44), 2)
    assert size == 44 and lines == ["features trace from", "quote to release"]


def test_short_title_keeps_the_first_clause():
    assert short_title("Export the filtered report as a CSV file that respects filters") == \
        "Export the filtered report as a CSV file"
    assert short_title("Offer a dark theme") == "Offer a dark theme"


def test_html_is_self_contained_with_strict_csp():
    html = render_html(example())
    assert f'content="{CSP}"' in html
    assert "<script" not in html and "http://" not in html.replace("http://www.w3.org", "")
    assert "font-src data:" in html and "@font-face" in html
    assert "prefers-color-scheme:dark" in html and "data-theme=dark" in html


def test_html_and_svg_escape_untrusted_text(tmp_path):
    a = evil_analysis(tmp_path)
    for out in (render_html(a), render_svg(a), render_markdown(a)):
        assert EVIL not in out
    assert "&lt;script&gt;" in render_html(a)


def test_svg_card_root_and_fonts():
    svg = render_svg(example())
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" '
                          'viewBox="0 0 1200 630"')
    assert '<rect width="1200" height="630" fill="#9D174D"/>' in svg
    assert "JetBrains Mono\";font-style" not in svg  # only the sans is embedded
    assert "github.com/yashkkapilesh/trace-graph" in svg


def test_svg_text_stays_inside_the_card():
    svg = render_svg(example())
    for x in re.findall(r'<text x="([\d.]+)"', svg):
        assert 0 <= float(x) <= 1200 - 48


def test_card_caps_long_line_lists(tmp_path):
    spec = "# PRD: Many\n\n" + "".join(f"- **REQ-{i}** Feature number {i}\n" for i in range(1, 16))
    svg = render_svg(analyze(build_graph([write(tmp_path, {"spec.md": spec})])))
    assert "+ 7 more lines" in svg
    assert "REQ-9" not in svg


def test_terminal_fits_80_columns_and_has_no_ansi_by_default():
    out = render_text(example())
    assert "\033[" not in out
    assert max(len(line) for line in out.splitlines()) <= 80
    assert out.splitlines()[2] == "4 of 9 features trace from quote to release"


def test_terminal_color_uses_wine_for_the_count():
    out = render_text(example(), color=True)
    assert "\033[1;38;5;161m4\033[0m" in out


def test_markdown_tables():
    md = render_markdown(example())
    assert md.startswith("# 4 of 9 features trace from quote to release")
    assert "| **REQ-8** Export any report as a PDF with the workspace logo | `Marco L9` | missing" \
        in md


def test_badge_colours():
    assert color_for(95) == "brightgreen" and color_for(80) == "green" and color_for(10) == "red"
    assert badge_url(79.6) == "https://img.shields.io/badge/traceability-80%25-green"


def test_empty_graph_renders(tmp_path):
    a = analyze(build_graph([write(tmp_path, {"notes.md": "nothing here"})]))
    assert finding(a) == "No requirements found to trace"
    for out in (render_html(a), render_svg(a), render_text(a), render_markdown(a)):
        assert out
    json.loads(__import__("trace_graph.report.jsonout", fromlist=["x"]).render_json(a))

"""Command line interface.

    trace-graph build PATH... [--db FILE]          ingest and link, write the SQLite graph
    trace-graph report   [-f text|md|json|html|svg|badge] [--out-dir DIR] [--fail-under N]
    trace-graph why QUERY                          the provenance chain of a feature
    trace-graph impact NODE                        what changing an item touches
    trace-graph gaps     [--max-gaps N]            only the gaps
    trace-graph mcp                                MCP server on stdio
    trace-graph --demo                             keyless demo on the bundled workspace

Every query command reads ``--db`` (default ``.trace-graph.db``), or builds in memory from
``--from PATH...``, or uses the bundled example with ``--demo``.
Exit codes: 0 ok, 1 gate failed (--fail-under / --max-gaps), 2 usage or input error.
"""

from __future__ import annotations

import argparse
import os
import sys
from importlib import resources
from pathlib import Path

from . import __version__
from .badge import badge_markdown
from .engine import Analysis, analyze, build_graph, impact, why
from .ids import DEFAULT_REQ_PREFIXES
from .ingest import IngestError
from .link import DEFAULT_MIN_SIMILARITY
from .redact import Redactor
from .sources import Context
from .store import DEFAULT_DB, StoreError, load, save

FORMATS = ("text", "md", "json", "html", "svg", "badge")
EXT = {"text": "txt", "md": "md", "json": "json", "html": "html", "svg": "svg", "badge": "badge.md"}


class UsageError(Exception):
    pass


def demo_path() -> Path:
    return Path(str(resources.files("trace_graph").joinpath("demo", "workspace")))


def _color(args: argparse.Namespace, stream: object = sys.stdout) -> bool:
    if getattr(args, "no_color", False) or os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return bool(getattr(stream, "isatty", lambda: False)()) and not getattr(args, "output", None)


# --------------------------------------------------------------------------- arguments


def _build_opts(p: argparse.ArgumentParser) -> None:
    g = p.add_argument_group("linking (build, --from, --demo)")
    g.add_argument("--project", default="", help="project name for titles (default: the "
                   "title of the document that defines requirements)")
    g.add_argument("--req-prefix", default=",".join(DEFAULT_REQ_PREFIXES), metavar="LIST",
                   help="requirement id prefixes (default: %(default)s)")
    g.add_argument("--min-similarity", type=float, default=DEFAULT_MIN_SIMILARITY, metavar="F",
                   help="TF-IDF cosine threshold for inferred links (default: %(default)s)")
    g.add_argument("--no-similarity", action="store_true",
                   help="link by ids only; never infer links from text similarity")
    g.add_argument("--redact", action="store_true",
                   help="mask emails and phone numbers before anything is stored")
    g.add_argument("--redact-names", default="", metavar="LIST",
                   help="comma-separated names to mask (e.g. interviewees)")


def _graph_opts(p: argparse.ArgumentParser) -> None:
    g = p.add_argument_group("graph")
    src = g.add_mutually_exclusive_group()
    src.add_argument("--db", default=None, metavar="FILE",
                     help=f"graph database written by build (default: {DEFAULT_DB})")
    src.add_argument("--from", dest="from_paths", nargs="+", metavar="PATH",
                     help="build in memory from these files/folders instead of a database")
    src.add_argument("--demo", action="store_true",
                     help="use the bundled example workspace (no key, no network)")
    p.add_argument("--no-color", action="store_true", help="plain output (also NO_COLOR=1)")
    _build_opts(p)


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="trace-graph",
        description="Why does this feature exist? Traceability from customer quote to "
                    "requirement, ticket, PR, test and release, from your own files. "
                    "Deterministic and local.",
        epilog="Examples:\n"
               "  trace-graph --demo\n"
               "  trace-graph build ./docs ./research ./exports ./tests CHANGELOG.md\n"
               "  trace-graph why \"export button\"\n"
               "  trace-graph report --out-dir trace-report --fail-under 70\n",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"trace-graph {__version__}")
    ap.add_argument("--demo", action="store_true", dest="top_demo",
                    help="run the report on the bundled example (same as: report --demo)")
    ap.add_argument("--no-color", action="store_true", dest="top_no_color",
                    help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="command", metavar="COMMAND")

    b = sub.add_parser("build", help="ingest files and folders, link them, write the graph",
                       description="Ingest Markdown/transcripts, Linear/Jira CSV, GitHub JSON, "
                                   "git log, test files and changelogs; link them; write SQLite.")
    b.add_argument("paths", nargs="+", metavar="PATH")
    b.add_argument("--db", default=DEFAULT_DB, metavar="FILE",
                   help="where to write the graph (default: %(default)s)")
    b.add_argument("-q", "--quiet", action="store_true")
    _build_opts(b)

    r = sub.add_parser("report", help="the full report (terminal, md, json, html, svg, badge)")
    _graph_opts(r)
    r.add_argument("-f", "--format", choices=FORMATS, default="text")
    r.add_argument("-o", "--output", metavar="FILE", help="write to a file instead of stdout")
    r.add_argument("--out-dir", metavar="DIR", help="write every format into DIR")
    r.add_argument("--fail-under", type=float, metavar="N",
                   help="exit 1 if traceability (%% of stations linked) is below N")
    r.add_argument("--max-gaps", type=int, metavar="N", help="exit 1 if there are more than N gaps")
    r.add_argument("-q", "--quiet", action="store_true", help="no terminal report with --out-dir")

    w = sub.add_parser("why", help="why does this feature exist? the provenance chain")
    w.add_argument("query", help="an id (REQ-2, BD-142, #45) or words (\"export button\")")
    _graph_opts(w)
    w.add_argument("-f", "--format", choices=("text", "md", "json"), default="text")
    w.add_argument("--llm", action="store_true",
                   help="add a model-written summary of the chain (BYOK, opt-in)")
    w.add_argument("--llm-dry-run", action="store_true",
                   help="print exactly what --llm would send, and send nothing")
    w.add_argument("--provider", choices=("auto", "anthropic", "openai", "ollama"),
                   default="auto")
    w.add_argument("--model", default=None)

    i = sub.add_parser("impact", help="what does changing this item touch?")
    i.add_argument("node", help="an id or words")
    _graph_opts(i)
    i.add_argument("-f", "--format", choices=("text", "json"), default="text")

    g = sub.add_parser("gaps", help="only the gaps, grouped by meaning")
    _graph_opts(g)
    g.add_argument("-f", "--format", choices=("text", "json"), default="text")
    g.add_argument("--max-gaps", type=int, metavar="N", help="exit 1 if there are more than N gaps")

    m = sub.add_parser("mcp", help="MCP server on stdio (trace_why, trace_impact, trace_gaps)")
    _graph_opts(m)
    return ap


# --------------------------------------------------------------------------- helpers


def _context(args: argparse.Namespace) -> Context:
    prefixes = tuple(p.strip().upper() for p in args.req_prefix.split(",") if p.strip())
    if not prefixes:
        raise UsageError("--req-prefix needs at least one prefix")
    for p in prefixes:
        if not p.isalnum():
            raise UsageError(f"invalid requirement prefix: {p}")
    names = [n for n in args.redact_names.split(",") if n.strip()]
    return Context(prefixes, Redactor(args.redact, names))


def _check_similarity(args: argparse.Namespace) -> None:
    if not 0.0 < args.min_similarity <= 1.0:
        raise UsageError("--min-similarity must be between 0 and 1")


def load_analysis(args: argparse.Namespace) -> Analysis:
    _check_similarity(args)
    if getattr(args, "demo", False):
        graph = build_graph([demo_path()], _context(args), args.project, args.min_similarity,
                            not args.no_similarity)
    elif getattr(args, "from_paths", None):
        graph = build_graph(args.from_paths, _context(args), args.project, args.min_similarity,
                            not args.no_similarity)
    else:
        graph = load(args.db or DEFAULT_DB)
        if args.project:
            graph.meta["project"] = args.project
    return analyze(graph)


def render(a: Analysis, fmt: str, color: bool = False) -> str:
    if fmt == "text":
        from .report.text import render_text
        return render_text(a, color)
    if fmt == "md":
        from .report.markdown import render_markdown
        return render_markdown(a)
    if fmt == "json":
        from .report.jsonout import render_json
        return render_json(a)
    if fmt == "html":
        from .report.html import render_html
        return render_html(a)
    if fmt == "svg":
        from .report.card import render_svg
        return render_svg(a)
    if fmt == "badge":
        return badge_markdown(a.score.traceability) + "\n"
    raise UsageError(f"unknown format: {fmt}")


def _write(path: str | Path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _gate(a: Analysis, fail_under: float | None, max_gaps: int | None) -> int:
    code = 0
    if fail_under is not None and a.score.traceability < fail_under:
        print(f"trace-graph: traceability {a.score.traceability:.0f}% is below --fail-under "
              f"{fail_under:g}", file=sys.stderr)
        code = 1
    if max_gaps is not None and a.score.gaps > max_gaps:
        print(f"trace-graph: {a.score.gaps} gaps, more than --max-gaps {max_gaps}",
              file=sys.stderr)
        code = 1
    return code


# --------------------------------------------------------------------------- commands


def cmd_build(args: argparse.Namespace) -> int:
    _check_similarity(args)
    graph = build_graph(args.paths, _context(args), args.project, args.min_similarity,
                        not args.no_similarity)
    path = save(graph, args.db)
    if not args.quiet:
        a = analyze(graph)
        s = a.score
        print(f"trace-graph: {len(graph.sources)} files, {s.nodes} items, {s.links} links "
              f"({s.inferred_links} inferred) -> {path}")
        print(f"trace-graph: {s.complete} of {s.lines} lines complete, "
              f"{s.traceability:.0f}% of stations linked, {s.gaps} gaps")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    a = load_analysis(args)
    if args.out_dir:
        out = Path(args.out_dir)
        stem = "trace-graph"
        for fmt in FORMATS:
            _write(out / f"{stem}.{EXT[fmt]}", render(a, fmt, False))
        if not args.quiet:
            sys.stdout.write(render(a, "text", _color(args)))
            print(f"trace-graph: wrote {len(FORMATS)} files to {out}/", file=sys.stderr)
    elif args.output:
        _write(args.output, render(a, args.format, False))
    else:
        sys.stdout.write(render(a, args.format, _color(args) if args.format == "text" else False))
    return _gate(a, args.fail_under, args.max_gaps)


def cmd_why(args: argparse.Namespace) -> int:
    a = load_analysis(args)
    result = why(a, args.query)
    if args.llm or args.llm_dry_run:
        from .llm import LLMError, build_prompt, narrate
        if args.llm_dry_run:
            print("trace-graph: --llm would send exactly this text (and nothing else):\n",
                  file=sys.stderr)
            print(build_prompt(a, result), file=sys.stderr)
        else:
            try:
                narrate(a, result, args.provider, args.model,
                        notify=lambda m: print(m, file=sys.stderr))
            except LLMError as exc:
                print(f"trace-graph: {exc}", file=sys.stderr)
                return 2
    if args.format == "json":
        import json

        from .report.jsonout import why_dict
        sys.stdout.write(json.dumps(why_dict(result), indent=2, ensure_ascii=False) + "\n")
    elif args.format == "md":
        from .report.markdown import render_why_markdown
        sys.stdout.write(render_why_markdown(a, result))
    else:
        from .report.text import render_why
        sys.stdout.write(render_why(a, result, _color(args)))
    return 0 if result["match"] is not None else 1


def cmd_impact(args: argparse.Namespace) -> int:
    a = load_analysis(args)
    result = impact(a, args.node)
    if args.format == "json":
        import json

        from .report.jsonout import impact_dict
        sys.stdout.write(json.dumps(impact_dict(result), indent=2, ensure_ascii=False) + "\n")
    else:
        from .report.text import render_impact
        sys.stdout.write(render_impact(a, result, _color(args)))
    return 0 if result["match"] is not None else 1


def cmd_gaps(args: argparse.Namespace) -> int:
    a = load_analysis(args)
    if args.format == "json":
        import json
        sys.stdout.write(json.dumps([g.to_dict() for g in a.gaps], indent=2,
                                    ensure_ascii=False) + "\n")
    else:
        from .report.text import _Paint, gap_rows
        sys.stdout.write("\n".join(gap_rows(a, _Paint(_color(args)))) + "\n")
    return _gate(a, None, args.max_gaps)


def cmd_mcp(args: argparse.Namespace) -> int:
    from .mcp import serve
    a = load_analysis(args)
    return serve(a)


def main(argv: list[str] | None = None) -> int:
    ap = parser()
    argv = list(sys.argv[1:] if argv is None else argv)
    args = ap.parse_args(argv)
    if args.command is None:
        if not args.top_demo:
            ap.print_help()
            return 2
        argv = ["report", "--demo"] + (["--no-color"] if args.top_no_color else [])
        args = ap.parse_args(argv)
    if args.top_demo and hasattr(args, "demo") and not (args.db or args.from_paths):
        args.demo = True
    if args.top_no_color:
        args.no_color = True
    handlers = {"build": cmd_build, "report": cmd_report, "why": cmd_why, "impact": cmd_impact,
                "gaps": cmd_gaps, "mcp": cmd_mcp}
    try:
        return handlers[args.command](args)
    except (UsageError, IngestError, StoreError) as exc:
        print(f"trace-graph: {exc}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0
    except KeyboardInterrupt:
        return 130

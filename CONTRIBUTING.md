# Contributing to trace-graph

Thanks for helping keep the "why" behind features findable. Contributions of every size are
welcome: a parser for the export your team uses, an id pattern, a keyword that should count
as an explicit link, or a bug report with a tiny made-up repro.

## Dev setup

```bash
git clone https://github.com/yashkkapilesh/trace-graph && cd trace-graph
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
trace-graph --demo
```

Runtime code must stay **standard library only** (Python 3.10+). `pytest` and `ruff` are
dev-only.

## Run the checks

```bash
ruff check .
python -m pytest -q
# if your change affects output, regenerate the committed examples:
cd examples
trace-graph report --from workspace --out-dir output -q
trace-graph report --from workspace --no-color > output/trace-graph.txt
trace-graph why "export button" --from workspace --no-color > output/why-export-button.txt
trace-graph impact "#45" --from workspace --no-color > output/impact-pr-45.txt
```

If the HTML or the card changes, refresh `docs/report.png` (1280x800 at device scale
factor 2, light) with Playwright or any browser. To record a terminal demo, run
`vhs docs/demo.tape`.

The bundled demo (`src/trace_graph/demo/workspace/`) is a copy of `examples/workspace/`;
a test fails if they drift. Copy the folder when you edit the example.

## Project layout

| Module | What it does |
|---|---|
| `sources/` | **One parser per input format** (start here to add a source) |
| `ids.py` | Reference patterns: requirement ids, ticket keys, PR numbers, SHAs, versions, `file:line`, explicit-link keywords |
| `ingest.py` | Walks folders, size caps, picks a parser per file |
| `link.py` | Resolves references to nodes; similarity links (TF-IDF cosine) |
| `text.py` | Tokenizer, stemmer, TF-IDF |
| `engine.py` | Trace lines, gaps, score, `why`, `impact` |
| `store.py` | SQLite save and load |
| `mcp.py` | MCP server over stdio |
| `llm.py` | Optional BYOK summary for `why --llm` |
| `report/` | Terminal, Markdown, JSON, HTML, SVG card; `transit.py` draws the line map |

## How to add a source

A source is a small module in `src/trace_graph/sources/` that exposes
`SOURCE = Source(name, priority, detect, parse)`:

```python
def detect(rel: str, head: str) -> bool:          # rel path + first 8 KiB of the file
    return rel.endswith(".mytool.json")

def parse(ctx: Context, rel: str, text: str) -> tuple[list[Node], list[RawRef]]:
    nodes = [Node("ABC-1", TICKET, "Title", "Title and body", f"{rel}:2")]
    refs = find_refs("ABC-1", "Implements REQ-4", f"{rel}:2")   # candidate links
    return nodes, refs
```

Then add it to `_registry()` in `sources/__init__.py`. Lower `priority` runs first; richer
sources (GitHub JSON) run before thinner ones (git log) so their titles win.

Rules for parsers:
- Read text only. Never import, execute or shell out to anything in the input.
- Never read people columns (assignee, reporter, author). Pass user-visible text through
  `ctx.clean()` so `--redact` works.
- Use the stage that matches the item: `quote`, `requirement`, `ticket`, `pr` (PRs and
  commits), `test`, `release`.
- Add tests in `tests/test_sources.py`: one fixture that should link and one that should not.

## How to add a link rule

- **New id shape**: add a pattern to `ids.py` and resolve it in `link.resolve()`.
- **New explicit keyword** (e.g. `Satisfies:`): add it to `EXPLICIT_WORDS` in `ids.py`.
- **Similarity**: tune `DEFAULT_MIN_SIMILARITY` or the stage pairs in
  `link.link_lexical()`; include before/after numbers on the example in your PR.

Changes must keep the output deterministic: same files in, same graph, same score.

## Pull requests

Small and focused, with tests, and a line in `CHANGELOG.md` under "Unreleased". Be kind in
reviews; see the [Code of Conduct](CODE_OF_CONDUCT.md).

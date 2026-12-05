# trace-graph

trace-graph answers "why does this feature exist?" It links customer quotes, requirements,
tickets, PRs, tests and releases from your own files into a local graph, so BAs, PMs and
auditors can follow any feature from the words a customer said to the release that shipped it.

[![CI](https://github.com/yashkkapilesh/trace-graph/actions/workflows/ci.yml/badge.svg)](https://github.com/yashkkapilesh/trace-graph/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![traceability: 80%](https://img.shields.io/badge/traceability-80%25-green)](examples/output/trace-graph.md)

![Share card: 4 of 9 features trace from quote to release, with every feature drawn as a transit line](examples/output/trace-graph.svg)

![The HTML report: the finding, the key figures and the line map of every requirement](docs/report.png)

## What's New

- **v0.1.0 (2026-12-05)**: first release. CLI with `build`, `why`, `impact`, `gaps` and
  `report`, a local SQLite graph, an MCP server, parsers for Markdown, transcripts,
  Linear/Jira CSV, GitHub JSON, git log, tests and changelogs, a transit-map HTML report,
  an SVG share card, a badge and a GitHub Action. See [CHANGELOG](CHANGELOG.md).

## Why

Six months after launch nobody can say who asked for a feature, which ticket built it, or
whether it was ever tested. The quote lives in a research folder, the requirement in a PRD,
the ticket in Linear or Jira, the code in a PR, the test in the repo and the release in a
changelog. The thread between them is in people's heads.

trace-graph reads those files where they already are and rebuilds the thread. Each
requirement becomes a line with six stations: quote, requirement, ticket, PR, test, release.
Missing stations are gaps you can close. Shared stations (one PR that built two
requirements, one release that shipped four) are interchanges.

## Quickstart

```bash
pipx install trace-graph            # or: pip install trace-graph   (Python 3.10+, zero dependencies)
trace-graph --demo                  # keyless demo on the bundled example workspace
trace-graph why "export button" --demo
```

On your own files:

```bash
gh api "repos/OWNER/REPO/pulls?state=all" --paginate > exports/pulls.json
git log --no-merges -n 500 > exports/git-log.txt
# plus a Linear or Jira "Export CSV" into exports/

trace-graph build ./docs ./research ./exports ./tests CHANGELOG.md   # writes .trace-graph.db
trace-graph why "export button"
trace-graph impact BD-142
trace-graph report --out-dir trace-report    # HTML, SVG card, Markdown, JSON, badge
```

From source:

```bash
git clone https://github.com/yashkkapilesh/trace-graph && cd trace-graph
pip install -e .
trace-graph report --from examples/workspace
# or without installing:
PYTHONPATH=src python -m trace_graph --demo
```

## Sample output

Real output of `trace-graph why "export button" --demo`:

```text
Why does “export button” exist?
Best match: BD-142 “CSV export of the filtered report” (ticket,
exports/linear-issues.csv:3)

REQ-2  Export the filtered report as a CSV file that respects the active filters
  ●  Quote        Dana L9 “Every Monday I filter the report by team and date
  ┃               range, then copy the table into a spreadsheet so I can export
  ┃               it to the CSV my director wants.”
  ┃               research/interview-03-dana.md:9 linked by id
  ●  Requirement  REQ-2 Export the filtered report as a CSV file that respects
  ┃               the active filters
  ┃               docs/prd-reports-2.md:15
  ●  Ticket       BD-142 CSV export of the filtered report
  ┃               exports/linear-issues.csv:3
  ●  PR           #45 Reports: filters and CSV export
  ┃               exports/github-pulls.json:1
  ●  Test         test_export_csv_respects_filters
  ┃               tests/test_reports.py:10
  ●  Release      v2.4.0 (2026-11-14)
                  CHANGELOG.md:13
  6 of 6 stations linked

Other matches: #45, test_export_csv_respects_filters, REQ-8
```

And the start of `trace-graph --demo` (full run in
[examples/output/trace-graph.txt](examples/output/trace-graph.txt)):

```text
trace-graph  Brightdesk Reports 2.0  (11 files)

4 of 9 features trace from quote to release
43 of 54 stations on the 9 lines of “Brightdesk Reports 2.0” are linked. 2
features have no customer evidence, 1 shipped untested, 1 is not built, 1 was
never ticketed and 1 is not released.

  Stations linked              80%
  Traced end to end            4/9
  Gaps to close                 11
  Links inferred              7/42

                                    Quote  Req    Ticket    PR     Test  Release
  REQ-1 Filter any report by date…  ●━━━━━━━●━━━━━━━●━━━━━━━●━━━━━━━●━━━━━━━●
  REQ-2 Export the filtered repor…  ●━━━━━━━●━━━━━━━●━━━━━━━●━━━━━━━●━━━━━━━●
  REQ-3 Schedule a weekly report…   ●═══════●━━━━━━━●━━━━━━━●═══════●━━━━━━━●
  REQ-4 Show first-response time…   ●═══════●━━━━━━━●━━━━━━━●━━━━━━━●━━━━━━━●
  REQ-5 Share a read-only report…   ○┄┄┄┄┄┄┄●━━━━━━━●━━━━━━━●━━━━━━━●━━━━━━━●
  REQ-6 Offer a dark theme for da…  ●═══════●━━━━━━━●━━━━━━━●┄┄┄┄┄┄┄○┄┄┄┄┄┄┄●
  REQ-7 Alert the team lead         ●═══════●━━━━━━━●┄┄┄┄┄┄┄○┄┄┄┄┄┄┄○┄┄┄┄┄┄┄○
  REQ-8 Export any report as a PDF  ●═══════●┄┄┄┄┄┄┄○┄┄┄┄┄┄┄○┄┄┄┄┄┄┄○┄┄┄┄┄┄┄○
  NFR-1 Load any report in under…   ○┄┄┄┄┄┄┄●━━━━━━━●━━━━━━━●═══════●┄┄┄┄┄┄┄○
                                    ━ id link  ═ inferred  ┄ missing

Gaps to close (11)

  Requirements with no customer evidence
    REQ-5     Has no quote, call or research note behind it.
              docs/prd-reports-2.md:20
    NFR-1     Has no quote, call or research note behind it.
              docs/prd-reports-2.md:25
              Fix: Link the interview, call or data that motivated it (an
              “Evidence: notes.md:12” line under the requirement), or label it a
              bet.

  Specified but never ticketed
    REQ-8     Stops at the spec: no ticket, PR, test or release.
              docs/prd-reports-2.md:24
              Fix: Create a ticket that mentions the requirement id, or move it
  ...
```

The heavy track is a link made by an id, the double track a link inferred from text
similarity, the dotted track a missing station. The HTML report draws the same map, explains
each line station by station with the file it came from, lists the inferred links with
their similarity so you can check them, and follows your light or dark setting. It has no
JavaScript and loads nothing remote.

## What it reads

| Input | How to get it | Becomes |
|---|---|---|
| Markdown specs (`- **REQ-2** ...`, `### NFR-1: ...`, table rows) | your PRD or BRD | requirements |
| Research notes (blockquotes, quoted sentences) | interview notes, synthesis docs | quotes |
| WebVTT / SRT transcripts (interviewer turns skipped) | Zoom, Meet, Dovetail exports | quotes |
| Linear CSV, Jira CSV (or any CSV with an id and a title column) | "Export CSV" | tickets (or requirements, if the ids are `REQ-n`) |
| GitHub JSON: pulls, issues, commits, releases | `gh api ... --paginate`, `gh pr list --json ...` | PRs, tickets, releases |
| `git log` output (squash commits fold into their PR) | `git log --no-merges > git-log.txt` | PRs and commits |
| pytest, Go, JS/TS test files and Gherkin `.feature` files | your repo | tests |
| `CHANGELOG.md` (Keep a Changelog or `## v1.2.3`) | your repo | releases |

Files are read as text and never executed. People columns (assignee, reporter) and commit
authors are never read.

## How linking works

| Order | Method | Fires on | Confidence |
|---|---|---|---|
| 1 | explicit | an id on a line with `Implements:`, `Closes`, `Fixes`, `Refs:`, `Evidence:`, `Covers:`; a `file.md:12` pointer to a quote; a Gherkin `@REQ-5` tag; a CSV link or fix-version column | 1.0 |
| 2 | mention | an id anywhere in the text: `REQ-2`, `BD-142`, `#45`, a commit SHA, `v2.4.0` | 0.95 |
| 3 | lexical | TF-IDF cosine similarity between adjacent stages (quote to requirement, requirement to ticket, ticket to PR, requirement to test), only where no id link exists; threshold `--min-similarity` (default 0.24) | the cosine score |

References only resolve to items that exist, so look-alikes such as `UTF-8` never create
links. References to a known ticket prefix that is missing from the inputs are reported.

**Lines.** One per requirement. A station is present when anything of that stage connects to
the requirement directly or through its tickets and PRs. A station reached only through a
lexical link is marked inferred.

**Score.** `traceability = linked stations / (requirements x 6)`. The finding counts lines
with all six stations. Badge colours: 90 or more brightgreen, 75 green, 60 yellow,
40 orange, else red.

**Gaps**, grouped by meaning:

| Gap | When |
|---|---|
| `no-evidence` | a requirement with no quote behind it |
| `no-ticket`, `not-built`, `unreleased` | where a line stops (one gap, not one per missing station) |
| `untested` and other holes | a station missing in the middle of a line |
| `unplanned-work` | a ticket that serves no requirement (with the PRs it led to) |
| `untraced-change`, `untraced-test` | a PR or test with no ticket or requirement |
| `unused-evidence` | a quote nobody acted on, with the closest requirement and its similarity |
| `dangling-ref` | an id that points at something not in the inputs |

Same files in, same graph, same score. No model is involved unless you ask for one.

## CLI

```text
trace-graph build PATH... [--db FILE] [--project NAME] [--req-prefix LIST]
                          [--min-similarity F] [--no-similarity] [--redact] [--redact-names LIST]
trace-graph report  [--db FILE | --from PATH... | --demo] [-f text|md|json|html|svg|badge]
                    [-o FILE] [--out-dir DIR] [--fail-under N] [--max-gaps N]
trace-graph why QUERY     [-f text|md|json] [--llm] [--llm-dry-run] [--provider P] [--model M]
trace-graph impact NODE   [-f text|json]
trace-graph gaps          [-f text|json] [--max-gaps N]
trace-graph mcp           [--db FILE | --from PATH... | --demo]
trace-graph --demo
```

- Exit codes: `0` ok, `1` gate failed (`--fail-under`, `--max-gaps`) or `why` found nothing,
  `2` usage or input error.
- The graph is a plain SQLite file; query it directly if you like:
  `sqlite3 .trace-graph.db "select src, dst, method, confidence from edges"`.

## MCP server

`trace-graph mcp` speaks MCP over stdio (JSON-RPC 2.0, zero dependencies) and exposes four
read-only tools over one graph:

| Tool | Answers |
|---|---|
| `trace_why(query)` | why does this feature exist? the provenance chain |
| `trace_impact(node)` | what does changing this item touch? |
| `trace_gaps(kind?)` | the gaps, optionally filtered by kind |
| `trace_summary()` | the score, every line and every gap as Markdown |

Claude Code:

```bash
claude mcp add trace-graph -- trace-graph mcp --db /path/to/.trace-graph.db
```

Cursor (`.cursor/mcp.json`) or any MCP client:

```json
{
  "mcpServers": {
    "trace-graph": { "command": "trace-graph", "args": ["mcp", "--db", "/path/to/.trace-graph.db"] }
  }
}
```

Try it without your own data: `"args": ["mcp", "--demo"]`.

## GitHub Action: traceability gate

```yaml
# .github/workflows/trace-graph.yml
name: Traceability
on: [pull_request]
permissions:
  contents: read
jobs:
  trace:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - run: git log --no-merges -n 500 > git-log.txt
      - uses: yashkkapilesh/trace-graph@v0.1.0   # pin to a commit SHA in production
        with:
          paths: "docs research exports tests CHANGELOG.md git-log.txt"
          fail-under: "75"
```

Inputs: `paths`, `fail-under`, `max-gaps`, `out-dir`, `python-version`. Outputs:
`traceability`, `gaps`. The Markdown report goes to the job summary and every format to
`trace-graph-report/`. Full example: [examples/github-workflow.yml](examples/github-workflow.yml).

## Use it from your AI agent

The [Agent Skill](skill/trace-graph/SKILL.md) tells the agent to run the deterministic CLI
and then explain the chain and the gaps in plain words.

| Harness | Install |
|---|---|
| Claude Code | `cp -r skill/trace-graph ~/.claude/skills/` (and add the MCP server above) |
| Codex CLI | reference `skill/trace-graph/SKILL.md` from your `AGENTS.md` |
| Cursor | add `skill/trace-graph/SKILL.md` as a project rule (`.cursor/rules/trace-graph.md`) |
| Gemini CLI | reference `skill/trace-graph/SKILL.md` from your `GEMINI.md` |

Then ask: *"Why does the CSV export exist, and was it tested?"*

## Why not Jira links, Productboard or just asking a chatbot?

Jira and Linear can link issues, but only to other issues, and only when someone clicks;
the customer quote and the test live elsewhere. Requirements tools such as Jama or Polarion
do full traceability, at enterprise prices and only for what is typed into them.
Productboard and Dovetail connect insights to features but stop before the code. A chatbot
will give you a different chain every time and can invent the links. trace-graph is free,
local and deterministic: it reads the exports you already have, every link says how it was
made and where, and the inferred ones carry their similarity score.

## Privacy

- Runs entirely on your machine. No login, no telemetry, no network calls by default.
- The HTML report and SVG card are self-contained and load nothing remote.
- `why --llm` is opt-in. It sends **only** the provenance chain that `why` already printed
  (ids, titles, quote text and file:line), prints what it is about to send, and never
  changes the graph or the score. `--llm-dry-run` prints the exact payload and sends
  nothing. Keys come from environment variables and are never stored.
- People columns and commit authors are never read. `--redact` masks emails and phone
  numbers and `--redact-names "Dana,Marco"` masks names before anything is stored.

## Configuration

| Setting | How |
|---|---|
| Requirement ids | `--req-prefix REQ,FR,NFR,BR,US,AC` (the default) or your own, e.g. `CAP,SYS` |
| Similarity links | `--min-similarity 0.24` (raise for fewer inferred links), `--no-similarity` for ids only |
| Project name | `--project "Reports 2.0"` (default: the title of the spec) |
| Graph file | `--db .trace-graph.db` |
| LLM provider | `ANTHROPIC_API_KEY` (default model `claude-sonnet-5-5`), or `OPENAI_API_KEY` + `OPENAI_BASE_URL` + `--model`, or `OLLAMA_HOST` + `--model`; override the model with `TRACE_GRAPH_MODEL` |

## Roadmap

- Live adapters for the Linear, Jira and GitHub APIs (opt-in, behind tokens), with recorded fixtures
- Azure DevOps and Shortcut exports
- `trace-graph diff` between two builds: which lines broke this sprint
- Coverage files (`coverage.xml`) to mark tests that actually ran
- A requirements traceability matrix export (CSV / XLSX-friendly)

## Contributing

Every input format is a small parser in `src/trace_graph/sources/`, so adding the export your
team uses is a short PR. See [CONTRIBUTING.md](CONTRIBUTING.md), the
[Code of Conduct](CODE_OF_CONDUCT.md) and [SECURITY.md](SECURITY.md). To record a terminal
demo, run `vhs docs/demo.tape` ([vhs](https://github.com/charmbracelet/vhs)).

## Part of the PM tools family

Free, local-first, deterministic tools for product people:

- [momtest-lint](https://github.com/yashkkapilesh/momtest-lint): grades the interviewer, not the interview: a deterministic Interviewer Score for customer-interview transcripts
- [contradiction-miner](https://github.com/yashkkapilesh/contradiction-miner): research synthesis that surfaces disagreement (tensions backed by verified quotes) instead of averaging it away
- [pulse](https://github.com/yashkkapilesh/pulse): what the internet said about your product in the last 30 days, as a weekly digest
- [churn-autopsy](https://github.com/yashkkapilesh/churn-autopsy): a cause-of-death certificate and coroner's report for every customer you lost
- [interview-copilot](https://github.com/yashkkapilesh/interview-copilot): a quiet Chrome side-panel co-pilot for live interviews, with a coverage heatmap
- [prdroast](https://github.com/yashkkapilesh/prdroast): roast my PRD: a deterministic 12-dimension critic with a shareable score card
- [reqlint](https://github.com/yashkkapilesh/reqlint): ESLint for requirements: 25 EARS/INCOSE rules, SARIF, GitHub Action and VS Code extension
- [spec-bridge](https://github.com/yashkkapilesh/spec-bridge): compiles a PRD into GitHub Spec Kit / OpenSpec specs with EARS criteria and a gap report
- [receipts](https://github.com/yashkkapilesh/receipts): an evidence-graded PRD: every claim tagged Evidence / Assumption / Opinion and linked to its source
- [edge-oracle](https://github.com/yashkkapilesh/edge-oracle): the unhappy-path generator: turns a user story into a ranked edge-case matrix and Gherkin
- [spec-drift](https://github.com/yashkkapilesh/spec-drift): did we build what we specified? a spec fidelity check for pull requests
- [trace-graph](https://github.com/yashkkapilesh/trace-graph): **this repo**
- [rice-calibrate](https://github.com/yashkkapilesh/rice-calibrate): a forecasting score for PMs: how well your RICE estimates matched reality
- [hippo-detector](https://github.com/yashkkapilesh/hippo-detector): roadmap provenance: which items came from customers, data or the loudest exec
- [premortem](https://github.com/yashkkapilesh/premortem): a red-team panel of five personas that attacks a bet before you make it
- [roadmap-timemachine](https://github.com/yashkkapilesh/roadmap-timemachine): churn analytics for roadmaps: what changed, slipped and thrashed
- [statusd](https://github.com/yashkkapilesh/statusd): cross-tool status diffs written for execs, engineering and sales
- [decision-ledger](https://github.com/yashkkapilesh/decision-ledger): product decision records detected, drafted and indexed from your conversations
- [meeting-receipt](https://github.com/yashkkapilesh/meeting-receipt): the cost and outcome of every meeting from your calendar
- [alignment-radar](https://github.com/yashkkapilesh/alignment-radar): a misalignment heatmap: do we actually agree on the goal?
- [exec-lens](https://github.com/yashkkapilesh/exec-lens): any doc rewritten for execs, sales and legal, each line linked to its source
- [ab-sanity](https://github.com/yashkkapilesh/ab-sanity): would your A/B test survive a stats reviewer?
- [track-audit](https://github.com/yashkkapilesh/track-audit): tracking plan vs code
- [metric-tree](https://github.com/yashkkapilesh/metric-tree): north-star metric decomposition
- [launch-gate](https://github.com/yashkkapilesh/launch-gate): launch readiness checks in CI
- [post-launch-review](https://github.com/yashkkapilesh/post-launch-review): an open post-launch evaluation
- [screen2process](https://github.com/yashkkapilesh/screen2process): as-is process maps from screen recordings
- [uat-runner](https://github.com/yashkkapilesh/uat-runner): from acceptance criteria to a recorded UAT run
- [rules-archaeologist](https://github.com/yashkkapilesh/rules-archaeologist): business rules dug out of legacy code
- [change-impact](https://github.com/yashkkapilesh/change-impact): BRD diff and impact analysis
- [pm-wrapped](https://github.com/yashkkapilesh/pm-wrapped): your year in product, as story cards
- [pm-bench](https://github.com/yashkkapilesh/pm-bench): an open benchmark of LLMs on PM work
- [product-sense-daily](https://github.com/yashkkapilesh/product-sense-daily): a daily product-sense puzzle
- [pm-interview-gym](https://github.com/yashkkapilesh/pm-interview-gym): mock PM interviews with rubric scoring
- [product-md](https://github.com/yashkkapilesh/product-md): product.md and a Product Context MCP: the anchor standard for the family

If trace-graph answered a "why does this exist?" for you, a star helps other PMs and BAs find it.

## License

[MIT](LICENSE) © 2026 yashkkapilesh

The HTML report and share card embed two fonts under the SIL Open Font License 1.1:
Schibsted Grotesk and JetBrains Mono. Their licences ship next to the font files in
[src/trace_graph/assets/fonts/](src/trace_graph/assets/fonts/).

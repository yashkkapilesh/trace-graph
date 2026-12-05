---
name: trace-graph
description: Answers "why does this feature exist?" by tracing it from customer quote to requirement, ticket, PR, test and release, using a deterministic local CLI over the user's own files (Markdown specs and research notes, VTT transcripts, Linear or Jira CSV exports, GitHub JSON from gh, git log, test files, CHANGELOG). Use when asked for traceability, a requirements traceability matrix, provenance of a feature, "who asked for this", "what does changing X affect", impact analysis, audit evidence that requirements were tested and released, untested or unreleased requirements, work with no requirement, or a traceability score or badge.
---

# trace-graph: why does this feature exist?

The graph, the links and every number come from a deterministic CLI. Do not invent links,
scores or gaps yourself: run the tool, then explain what it found.

## 1. Run the CLI (local, no API key, no network)

```bash
pip install trace-graph            # or: pipx install trace-graph (Python 3.10+, stdlib only)

# Build the graph once from whatever the team has (folders are walked, formats auto-detected)
trace-graph build ./docs ./research ./exports ./tests CHANGELOG.md --db .trace-graph.db

trace-graph why "export button"          # provenance chain of one feature
trace-graph impact BD-142                # what changing an item touches
trace-graph gaps -f json                 # gaps grouped by meaning
trace-graph report -f json -o /tmp/trace.json
trace-graph report --out-dir trace-report  # HTML report, SVG card, Markdown, JSON, badge
```

- No files yet? `trace-graph --demo` and `trace-graph why "export button" --demo` run on a
  bundled example.
- Useful exports: `gh api repos/OWNER/REPO/pulls?state=all --paginate > pulls.json`,
  `git log --no-merges -n 500 > git-log.txt`, Linear or Jira "Export CSV".
- Exit code 1 only happens with `--fail-under` / `--max-gaps` (CI gate), or when `why`
  finds nothing.
- An MCP server is available: `trace-graph mcp --db .trace-graph.db` (tools `trace_why`,
  `trace_impact`, `trace_gaps`, `trace_summary`).

## 2. Read the JSON

`score.traceability` (% of the six stations linked across all requirement lines),
`score.complete_lines`, `lines[].stations[stage].nodes` and `.inferred`,
`gaps[]` (`kind`, `node`, `message`, `source`, `fix`), `edges[]` (`method`: explicit,
mention or lexical, with `confidence`).

## 3. Write the commentary (your value-add)

Lead with the finding line, e.g. "4 of 9 features trace from quote to release (80% of
stations linked)". Then:

1. **The answer to the question asked.** For `why`, retell the chain in plain words: who
   said what (quote and file:line), which requirement, which ticket and PR built it, which
   test protects it, which release shipped it. Say which links were inferred by
   similarity and how confident they are.
2. **Gaps that matter most:** requirements with no customer evidence (possible HiPPO
   features), shipped-but-untested work, work with no requirement.
3. **Concrete fixes**, using the `fix` text: which id to mention where.

Rules: never upgrade an inferred link to a certain one; say "inferred (0.31)" when the
JSON says lexical. Do not change the score. Critique the trace, never the people.

## Fallback if the CLI is not installed and cannot be installed

Do it by hand and say clearly that it is a manual estimate:
1. List requirement ids from the spec (REQ-1, FR-2, NFR-3).
2. For each, search tickets, PR descriptions, commit messages, test names/comments and the
   changelog for the id, then for the ticket keys and PR numbers you found.
3. Look for customer quotes in research notes with the same key words.
4. Print a table: requirement | quote | ticket | PR | test | release, with "missing" for
   gaps, and the share of filled cells.

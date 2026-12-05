# Changelog

## Unreleased

- Improve report navigation, keyboard focus, mobile controls, and print behavior while retaining the tool-specific visual system.

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-05

### Added
- `trace-graph` CLI (Python 3.10+, standard library only) with `build`, `report`, `why`,
  `impact`, `gaps` and `mcp` commands, and a keyless `--demo`.
- Pluggable sources: Markdown specs (requirement ids) and research notes (quotes), WebVTT/SRT
  transcripts, Linear and Jira CSV exports, GitHub JSON (pulls, issues, commits, releases),
  `git log` output (squash commits fold into their PR), pytest/Go/JS test files and Gherkin
  features, and CHANGELOG files.
- Linking by ids (requirement ids, ticket keys, PR numbers, SHAs, versions, `file:line`),
  explicit trailers and keywords (`Implements:`, `Closes`, `Evidence:`, `@REQ-5` tags), and
  TF-IDF cosine similarity with a confidence score for items that carry no ids.
- Local SQLite graph (`.trace-graph.db`) with a documented schema.
- Trace lines (one per requirement, six stations), traceability score, and gaps grouped by
  meaning: no customer evidence, not ticketed, not built, untested, unreleased, unplanned
  work, untraced changes and tests, unused evidence, dangling references.
- Outputs: terminal (80 columns, NO_COLOR), Markdown, JSON, a self-contained HTML report
  with a transit line map (no JavaScript, strict CSP, dark mode), a 1200x630 SVG share card
  and a shields.io badge. `--out-dir` writes them all.
- CI gating with `--fail-under` and `--max-gaps`, plus a composite GitHub Action.
- MCP server over stdio with `trace_why`, `trace_impact`, `trace_gaps` and `trace_summary`.
- Optional BYOK `why --llm` summary (Anthropic, OpenAI-compatible, Ollama) with
  `--llm-dry-run`; never changes the graph or the score.
- `--redact` / `--redact-names`, Agent Skill, example workspace and committed outputs.

[Unreleased]: https://github.com/yashkkapilesh/trace-graph/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/yashkkapilesh/trace-graph/releases/tag/v0.1.0

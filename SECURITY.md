# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | Yes       |
| < 0.1   | No        |

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub private vulnerability reporting:
**Security → Report a vulnerability** on https://github.com/yashkkapilesh/trace-graph.

- Acknowledgement within **3 business days**.
- Triage and severity assessment within **7 days**.
- Fix or mitigation for high/critical issues targeted within **30 days**, followed by a
  coordinated disclosure and a CHANGELOG entry crediting the reporter (if desired).

## Scope

In scope: the `trace-graph` CLI and library (`src/trace_graph`), the SQLite graph it writes,
the MCP server, the generated HTML/SVG/Markdown/JSON outputs, the composite GitHub Action
(`action.yml`) and the Agent Skill instructions.

Out of scope: vulnerabilities in third-party LLM providers, GitHub-hosted runners, or in the
files you choose to ingest.

## Threat model (local-first)

- **Inputs are untrusted.** Specs, transcripts, exports and test files may come from anyone.
  trace-graph only reads them as text: no `eval`/`exec`, no imports of test files, no
  `pickle`, no YAML, no shell. Files are size-capped (2 MiB each, 50 MiB and 5,000 files
  per run); symlinks, hidden folders and vendored folders are skipped; CSV and JSON item
  counts are capped.
- **Outputs are XSS-safe.** All input-derived text is escaped in the HTML report and SVG
  card, and raw HTML is neutralised in Markdown (which PR comments render). The HTML report
  contains no JavaScript and ships a strict Content-Security-Policy
  (`default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:`).
- **SQLite.** All queries are parameterised. The database is written atomically and opened
  read-only for queries.
- **MCP server.** Read-only over one graph loaded at start; no tool accepts a file path,
  so a client cannot make it read other files. Messages over 1 MiB are rejected.
- **No network by default.** The only network code is the optional `why --llm` summary. It
  sends only the provenance chain already printed (ids, titles, quote text, file:line),
  prints what it is sending, requires HTTPS (plain HTTP only for `localhost`, e.g. Ollama)
  and has a 60-second timeout. `--llm-dry-run` shows the exact payload without sending.
  API keys come from environment variables and are never written to disk, logs or reports.
- **Privacy.** People columns (assignee, creator, reporter) and commit authors are never
  read into the graph. `--redact` masks emails and phone numbers and `--redact-names`
  masks names before anything is stored.
- **GitHub Action.** Inputs reach the shell through environment variables (never
  interpolated into scripts), globbing is disabled, and the action installs trace-graph
  from its own checkout. Third-party actions are pinned by commit SHA.

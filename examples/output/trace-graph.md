# 4 of 9 features trace from quote to release

43 of 54 stations on the 9 lines of “Brightdesk Reports 2.0” are linked. 2 features have no customer evidence, 1 shipped untested, 1 is not built, 1 was never ticketed and 1 is not released.

![traceability: 80%](https://img.shields.io/badge/traceability-80%25-green)

| Figure | Value |
|---|---:|
| Of stations linked | 80% |
| Traced end to end | 4/9 |
| Gaps to close | 11 |
| Links inferred by similarity | 7/42 |

## Lines

| Requirement | Quote | Ticket | PR | Test | Release | Stations |
|---|---|---|---|---|---|---:|
| **REQ-1** Filter any report by date range, team and tag, and keep the filters in the URL | `Dana L9` | `BD-141` | `#45` | `test_filters_persist_in_url` | `v2.4.0` | 6/6 |
| **REQ-2** Export the filtered report as a CSV file that respects the active filters | `Dana L9` | `BD-142` | `#45` | `test_export_csv_respects_filters` | `v2.4.0` | 6/6 |
| **REQ-3** Schedule a weekly report email to a list of recipients, sent Monday 08:00 in the workspace time zone | `Marco L7` | `BD-145` | `#48` | `test_weekly_report_email_sends_to_all_recipients` | `v2.4.0` | 6/6 |
| **REQ-4** Show first-response time percentiles (p50 and p90) per team, with outliers marked | `Priya L9` | `BD-150` | `#51`, `e4f5a6b` | `test_first_response_p90_per_team` | `v2.4.0` | 6/6 |
| **REQ-5** Share a read-only report link with people outside the workspace | missing | `BD-151` | `#53` | `A share link expires after 30 days`, `An outside viewer opens a shared report` | `v2.4.1` | 5/6 |
| **REQ-6** Offer a dark theme for dashboards and reports | `Dana L13` | `BD-160` | `#55` | missing | `v2.4.1` | 5/6 |
| **REQ-7** Alert the team lead when the open backlog exceeds a threshold they set | `Dana L17` | `BD-163` | missing | missing | missing | 3/6 |
| **REQ-8** Export any report as a PDF with the workspace logo | `Marco L9` | missing | missing | missing | missing | 2/6 |
| **NFR-1** Load any report in under 2 seconds for 90 days of ticket data | missing | `PLAT-31` | `#57` | `test_report_loads_under_two_seconds_for_90_days` | missing | 4/6 |

## Gaps to close (11)

### Requirements with no customer evidence (2)

Fix: Link the interview, call or data that motivated it (an “Evidence: notes.md:12” line under the requirement), or label it a bet.

- REQ-5 has no quote, call or research note behind it. (`docs/prd-reports-2.md:20`)
- NFR-1 has no quote, call or research note behind it. (`docs/prd-reports-2.md:25`)

### Specified but never ticketed (1)

Fix: Create a ticket that mentions the requirement id, or move it out of scope.

- REQ-8 stops at the spec: no ticket, PR, test or release. (`docs/prd-reports-2.md:24`)

### Ticketed but not built (1)

Fix: Mention the ticket key in the PR description or a commit trailer (“Refs: BD-163”).

- REQ-7 stops at the ticket: no PR or commit yet. (`docs/prd-reports-2.md:23`)

### Built but not tested (1)

Fix: Add a test that names the requirement or ticket in a comment, docstring or tag (“# covers: REQ-6”).

- REQ-6 shipped without a linked test. (`docs/prd-reports-2.md:22`)

### Built but not released (1)

Fix: Add the PR number to the changelog entry of the release that ships it.

- NFR-1 is built and tested but not in any release. (`docs/prd-reports-2.md:25`)

### Work with no requirement (2)

Fix: Link the ticket to the requirement it serves, or add the requirement it implies to the spec.

- BD-170 “Rename Tags to Labels across the app” is not traced to any requirement. It led to #58. (`exports/linear-issues.csv:9`)
- PLAT-33 “Upgrade the charting library” is not traced to any requirement. (`exports/jira-platform.csv:3`)

### Changes with no ticket (1)

Fix: Mention a ticket or requirement in the PR description.

- #59 “chore: speed up CI cache” has no ticket or requirement. (`exports/github-pulls.json:8`)

### Evidence nobody acted on (2)

Fix: Decide: write a requirement for it, or note why not.

- Marco L13: “Honestly I'd love to see CSAT next to response time on one screen, per agent.” Closest requirement REQ-4 (similarity 0.07). (`research/interview-07-marco.md:13`)
- Priya L13: “Right now I work out the percentiles for each team in a sheet. It takes an hour every week.” Closest requirement REQ-4 (similarity 0.18). (`research/support-call-2026-10-02.vtt:13`)

## Links inferred by similarity

| From | To | Similarity | Shared terms |
|---|---|---:|---|
| `Dana L13` | `REQ-6` | 0.32 | dark, dashboard, theme |
| `Dana L17` | `REQ-7` | 0.37 | alert, backlog, threshold, open |
| `Marco L7` | `REQ-3` | 0.28 | email, list, monday, week |
| `Marco L9` | `REQ-8` | 0.56 | pdf, logo, export, report |
| `Priya L9` | `REQ-4` | 0.43 | outlier, first, p90, response |
| `NFR-1` | `test_report_loads_under_two_seconds_for_90_days` | 0.81 | 2, second, 90, load |
| `REQ-3` | `test_weekly_report_email_sends_to_all_recipients` | 0.38 | recipient, email, week, report |

---

Generated locally by [trace-graph](https://github.com/yashkkapilesh/trace-graph). Part of the PM tools family.

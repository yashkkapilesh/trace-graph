# PRD: Brightdesk Reports 2.0

Owner: Product, Support Analytics squad. Status: approved 2026-10-09.

## Problem

Support leads rebuild the same weekly numbers by hand. In discovery calls they described
copying report tables into spreadsheets, screenshotting charts for Monday stand-ups, and
having no view of response-time outliers per team.

## Requirements

- **REQ-1** Filter any report by date range, team and tag, and keep the filters in the URL.
  Evidence: interview-03-dana.md:9
- **REQ-2** Export the filtered report as a CSV file that respects the active filters.
  Evidence: interview-03-dana.md:9
- **REQ-3** Schedule a weekly report email to a list of recipients, sent Monday 08:00 in the
  workspace time zone.
- **REQ-4** Show first-response time percentiles (p50 and p90) per team, with outliers marked.
- **REQ-5** Share a read-only report link with people outside the workspace. The link
  expires after 30 days.
- **REQ-6** Offer a dark theme for dashboards and reports.
- **REQ-7** Alert the team lead when the open backlog exceeds a threshold they set.
- **REQ-8** Export any report as a PDF with the workspace logo.
- **NFR-1** Load any report in under 2 seconds for 90 days of ticket data.

## Out of scope

Custom report builders, and embedding reports in third-party tools.

## Open questions

Should scheduled emails attach the CSV or link to the report? (see BD-145)

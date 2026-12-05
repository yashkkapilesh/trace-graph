"""Report tests (excerpt from the Brightdesk app repo)."""


def test_filters_persist_in_url(client):
    """Covers REQ-1: filters survive a reload."""
    page = client.get("/reports/volume?team=emea&from=2026-10-01&to=2026-10-31&tag=billing")
    assert page.filters == {"team": "emea", "from": "2026-10-01", "to": "2026-10-31", "tag": "billing"}


def test_export_csv_respects_filters(client):
    # BD-142
    csv = client.get("/reports/volume.csv?team=emea").text
    assert all(row.startswith("emea,") for row in csv.splitlines()[1:])


def test_weekly_report_email_sends_to_all_recipients(mailer, scheduler):
    scheduler.run_due("2026-11-16T08:00:00")
    assert sorted(mailer.sent_to) == ["a@example.com", "b@example.com"]


def test_first_response_p90_per_team(metrics):
    # Verifies BD-150
    assert metrics.frt_percentile(team="emea", p=90) == 47


def test_report_loads_under_two_seconds_for_90_days(bench):
    assert bench.load("/reports/volume", days=90).seconds < 2.0

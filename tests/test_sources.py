import json

from trace_graph.models import PR, QUOTE, RELEASE, REQUIREMENT, TEST, TICKET
from trace_graph.redact import Redactor
from trace_graph.sources import (
    Context,
    changelog,
    csvs,
    detect,
    github,
    gitlog,
    markdown,
    testfiles,
    transcripts,
)

CTX = Context()


def test_markdown_requirements_with_continuation_evidence():
    text = "# PRD: X\n\n- **REQ-1** Export as CSV.\n  Evidence: notes.md:3\n\n### NFR-2: Fast\n"
    nodes, refs = markdown.parse(CTX, "spec.md", text)
    reqs = {n.id: n for n in nodes if n.kind == REQUIREMENT}
    assert set(reqs) == {"REQ-1", "NFR-2"}
    assert reqs["REQ-1"].title == "Export as CSV"
    assert reqs["REQ-1"].source == "spec.md:3"
    assert any(r.target == "notes.md:3" and r.kind == "fileline" for r in refs)


def test_markdown_mentions_mid_sentence_are_not_definitions():
    nodes, _ = markdown.parse(CTX, "x.md", "We discussed REQ-4 at length yesterday.\n")
    assert not nodes


def test_markdown_blockquotes_become_quotes_with_speaker():
    text = "# Interview 03: Dana, lead\n\n> \"Every Monday I copy the table into a sheet.\"\n"
    nodes, _ = markdown.parse(CTX, "research/i3.md", text)
    q = next(n for n in nodes if n.kind == QUOTE)
    assert q.label == "Dana L3" and q.title.startswith("Every Monday")


def test_transcript_skips_interviewer_and_short_cues():
    text = ("WEBVTT\n\n1\n00:00:01.000 --> 00:00:02.000\n"
            "<v Interviewer>How do you report today?\n\n"
            "2\n00:00:03.000 --> 00:00:05.000\n<v Priya>I need the p90 per team every week.\n\n"
            "3\n00:00:06.000 --> 00:00:07.000\n<v Priya>Yes.\n")
    nodes, _ = transcripts.parse(CTX, "call.vtt", text)
    assert [n.attrs["speaker"] for n in nodes] == ["Priya"]
    assert nodes[0].attrs["timestamp"] == "00:00:03.000"


def test_linear_csv_rows_become_tickets_with_refs():
    text = "ID,Title,Description,Assignee\nBD-1,Export,Implements REQ-2,Jo Bloggs\n"
    assert csvs.detect("x.csv", text)
    nodes, refs = csvs.parse(CTX, "x.csv", text)
    assert nodes[0].kind == TICKET and nodes[0].id == "BD-1"
    assert "Jo Bloggs" not in nodes[0].text  # people columns are never read
    assert refs[0].target == "REQ-2"


def test_jira_csv_fix_version_links_release():
    text = "Issue key,Summary,Fix Version/s\nPLAT-3,Upgrade,2.4.1\n"
    _, refs = csvs.parse(CTX, "j.csv", text)
    assert any(r.target == "v2.4.1" and r.kind == "version" and r.explicit for r in refs)


def test_csv_with_requirement_ids_yields_requirements():
    nodes, _ = csvs.parse(CTX, "r.csv", "Requirement ID,Summary\nREQ-9,Audit log\n")
    assert nodes[0].kind == REQUIREMENT


def test_github_pulls_issues_releases_and_commits():
    data = [
        {"number": 5, "title": "Add export", "body": "Closes BD-1", "merged_at": "2026-01-01"},
        {"number": 6, "title": "Bug", "body": ""},
        {"tag_name": "v1.0.0", "body": "- Add export (#5)", "published_at": "2026-01-02"},
        {"sha": "abc1234def5678", "commit": {"message": "fix: thing\n\nRefs: BD-2"}},
    ]
    text = json.dumps(data)
    assert github.detect("pulls.json", text)
    nodes, refs = github.parse(CTX, "pulls.json", text)
    kinds = {n.id: n.kind for n in nodes}
    assert kinds["#5"] == PR and kinds["#6"] == TICKET and kinds["v1.0.0"] == RELEASE
    assert kinds["c:abc1234def56"] == PR
    assert {("#5", "BD-1"), ("v1.0.0", "#5"), ("c:abc1234def56", "BD-2")} <= {
        (r.node_id, r.target) for r in refs}


def test_github_parser_ignores_malformed_json():
    assert github.parse(CTX, "x.json", "[{not json") == ([], [])


def test_git_log_squash_commit_aliases_pr_and_keeps_trailers():
    text = ("commit 9b8a7c6d5e4f3a2b1c0d\nAuthor: A <a@example.com>\nDate:   Fri\n\n"
            "    feat: export (#45)\n\n    Implements: REQ-1, REQ-2\n\n"
            "commit 1234567abcdef\nAuthor: B <b@example.com>\n\n    fix: rounding\n")
    assert gitlog.detect("log.txt", text)
    nodes, refs = gitlog.parse(CTX, "log.txt", text)
    assert [n.id for n in nodes] == ["#45", "c:1234567abcde"]
    assert {r.target for r in refs if r.node_id == "#45"} == {"REQ-1", "REQ-2"}
    assert all("example.com" not in n.text for n in nodes)  # authors are never stored


def test_python_test_functions_with_comment_refs():
    text = "def test_a():\n    # covers: REQ-6\n    pass\n\n\ndef test_b_export_csv():\n    pass\n"
    nodes, refs = testfiles.parse(CTX, "tests/test_x.py", text)
    assert [n.kind for n in nodes] == [TEST, TEST]
    assert nodes[0].source == "tests/test_x.py:1" and nodes[1].source == "tests/test_x.py:6"
    assert [(r.node_id.split("::")[1], r.target, r.explicit) for r in refs] == [
        ("test_a", "REQ-6", True)]


def test_gherkin_feature_tags_apply_to_every_scenario():
    text = "@REQ-5\nFeature: Share\n\n  Scenario: Opens link\n    Given x\n\n  @BD-9\n" \
           "  Scenario: Expires\n    Given y\n"
    nodes, refs = testfiles.parse(CTX, "share.feature", text)
    assert len(nodes) == 2
    by_test = {}
    for r in refs:
        by_test.setdefault(r.node_id.split("::")[1], set()).add(r.target)
    assert by_test == {"Opens link": {"REQ-5"}, "Expires": {"REQ-5", "BD-9"}}


def test_js_and_detect_routing():
    nodes, _ = testfiles.parse(CTX, "a.test.js", "it('exports csv', () => {})\n")
    assert nodes[0].attrs["name"] == "exports csv"
    assert detect("CHANGELOG.md", "# Changelog").name == "changelog"
    assert detect("docs/prd.md", "# PRD").name == "markdown"
    assert detect("tests/test_x.py", "").name == "tests"
    assert detect("image.png", "") is None


def test_changelog_releases_link_their_bullets():
    text = "# Changelog\n\n## [2.0.0] - 2026-11-01\n- Thing (#4)\n\n## v1.0.0\n- Old (BD-1)\n"
    nodes, refs = changelog.parse(CTX, "CHANGELOG.md", text)
    assert [n.id for n in nodes] == ["v2.0.0", "v1.0.0"]
    assert nodes[0].attrs["date"] == "2026-11-01"
    assert {(r.node_id, r.target) for r in refs} == {("v2.0.0", "#4"), ("v1.0.0", "BD-1")}


def test_redaction_applies_before_storage():
    ctx = Context(redactor=Redactor(True, ["Dana"]))
    text = ("# Interview 03: Dana, lead\n\n"
            "> \"Mail me at dana@example.com or +1 415 555 0100 please.\"\n")
    nodes, _ = markdown.parse(ctx, "i.md", text)
    q = nodes[0]
    assert "dana@example.com" not in q.text and "[email]" in q.text and "[phone]" in q.text
    assert q.attrs["speaker"] == "[name]"

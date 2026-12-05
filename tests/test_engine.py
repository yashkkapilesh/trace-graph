import json
import os

from helpers import MINI, WORKSPACE, example, write
from trace_graph.engine import analyze, build_graph, impact, search, why
from trace_graph.ingest import MAX_FILE_BYTES
from trace_graph.models import LEXICAL
from trace_graph.report.jsonout import render_json


def test_example_score_and_complete_lines():
    a = example()
    s = a.score
    assert (s.lines, s.complete, s.stations_present, s.stations_total) == (9, 4, 43, 54)
    assert round(s.traceability) == 80
    assert [ln.id for ln in a.lines if ln.complete] == ["REQ-1", "REQ-2", "REQ-3", "REQ-4"]


def test_lines_follow_document_order():
    assert [ln.id for ln in example().lines][-1] == "NFR-1"


def test_example_gap_kinds():
    kinds = [(g.kind, g.node) for g in example().gaps]
    assert ("no-evidence", "REQ-5") in kinds and ("no-evidence", "NFR-1") in kinds
    assert ("no-ticket", "REQ-8") in kinds
    assert ("not-built", "REQ-7") in kinds
    assert ("untested", "REQ-6") in kinds
    assert ("unreleased", "NFR-1") in kinds
    assert ("unplanned-work", "BD-170") in kinds and ("untraced-change", "#59") in kinds
    # PR #58 belongs to the unplanned ticket BD-170, so it is not reported twice.
    assert ("untraced-change", "#58") not in kinds
    assert len(kinds) == 11


def test_line_ends_report_one_gap_not_every_missing_station():
    gaps = [g.kind for g in example().gaps if g.node == "REQ-8"]
    assert gaps == ["no-ticket"]


def test_inferred_stations_are_marked():
    ln = {x.id: x for x in example().lines}
    assert ln["REQ-3"].stations["quote"].inferred
    assert not ln["REQ-1"].stations["quote"].inferred  # explicit Evidence: file:line
    assert ln["NFR-1"].stations["test"].inferred


def test_shared_nodes_appear_on_both_lines():
    ln = {x.id: x for x in example().lines}
    assert ln["REQ-1"].stations["pr"].nodes == ln["REQ-2"].stations["pr"].nodes == ["#45"]


def test_unused_evidence_gets_a_closest_requirement_hint():
    hints = [g.hint for g in example().gaps if g.kind == "unused-evidence"]
    assert any("REQ-4" in h for h in hints)


def test_why_free_text_finds_the_export_line():
    r = why(example(), "export button")
    assert r["match"].id == "BD-142"
    assert [ln.id for ln in r["lines"]] == ["REQ-2"]


def test_why_by_id_is_exact_and_case_insensitive():
    assert search(example().graph, "req-6")[0][0].id == "REQ-6"
    assert search(example().graph, "45")[0][0].id == "#45"


def test_why_orphan_returns_chain_without_lines():
    r = why(example(), "rename tags to labels")
    assert r["lines"] == []
    assert "BD-170" in r["chain"]["ticket"]


def test_why_no_match():
    assert why(example(), "zzzz qqqq")["match"] is None


def test_impact_includes_tests_on_the_same_lines():
    r = impact(example(), "#45")
    assert [ln.id for ln in r["lines"]] == ["REQ-1", "REQ-2"]
    assert len(r["downstream"]["test"]) == 2 and r["downstream"]["release"] == ["v2.4.0"]


def test_output_is_deterministic():
    one = render_json(analyze(build_graph([WORKSPACE])))
    two = render_json(analyze(build_graph([WORKSPACE])))
    assert one == two
    assert json.loads(one)["score"]["traceability"] == 79.6


def test_no_similarity_links_ids_only(tmp_path):
    g = build_graph([WORKSPACE], lexical=False)
    assert not any(e.method == LEXICAL for e in g.edges)
    assert analyze(g).score.complete == 2  # only REQ-1 and REQ-2 carry ids end to end


def test_higher_threshold_infers_fewer_links():
    loose = build_graph([WORKSPACE], min_similarity=0.2)
    strict = build_graph([WORKSPACE], min_similarity=0.5)
    n = [sum(e.method == LEXICAL for e in g.edges) for g in (loose, strict)]
    assert n[0] > n[1]


def test_mini_workspace_end_to_end(tmp_path):
    a = analyze(build_graph([write(tmp_path, MINI)]))
    ln = {x.id: x for x in a.lines}
    assert ln["REQ-1"].complete
    assert a.project == "Mini"
    assert ("unplanned-work", "FIN-2") in [(g.kind, g.node) for g in a.gaps]


def test_dangling_reference_to_known_prefix_is_a_gap(tmp_path):
    files = dict(MINI)
    files["issues.csv"] += "FIN-3,Follow-up,Depends on FIN-99,Todo\n"
    a = analyze(build_graph([write(tmp_path, files)]))
    assert any(g.kind == "dangling-ref" and "FIN-99" in g.message for g in a.gaps)
    # Look-alikes with unknown prefixes (UTF-8, ISO-8601) never become references.
    assert not any("UTF-8" in g.message for g in a.gaps)


def test_ingest_skips_hidden_large_and_symlinked_files(tmp_path):
    write(tmp_path, MINI)
    write(tmp_path, {".secret/spec.md": "- **REQ-50** Hidden requirement\n"})
    (tmp_path / "big.md").write_text("- **REQ-60** big\n" + "x" * (MAX_FILE_BYTES + 1))
    if hasattr(os, "symlink"):
        outside = tmp_path.parent / "outside-spec.md"
        outside.write_text("- **REQ-70** Linked from outside\n")
        (tmp_path / "link.md").symlink_to(outside)
    ids = set(build_graph([tmp_path]).nodes)
    assert not ids & {"REQ-50", "REQ-60", "REQ-70"}


def test_custom_requirement_prefixes(tmp_path):
    from trace_graph.sources import Context
    write(tmp_path, {"spec.md": "- **CAP-1** Capture payment\n- **REQ-1** Not a req here\n"})
    ids = set(build_graph([tmp_path], Context(("CAP",))).nodes)
    assert "CAP-1" in ids and "REQ-1" not in ids

from trace_graph.ids import find_refs, normalize_version, req_pattern
from trace_graph.text import TfIdf, stem, tokens


def test_tokens_split_snake_and_camel_case_and_drop_stopwords():
    assert tokens("test_export_csvRespectsFilters") == ["export", "csv", "respect", "filter"]
    assert "the" not in tokens("the report")


def test_number_words_fold_to_digits():
    assert tokens("loads under two seconds") == ["load", "2", "second"]


def test_stem_is_conservative():
    assert stem("exports") == stem("exporting") == stem("exported") == "export"
    assert stem("bus") == "bus"  # too short to strip


def test_tfidf_cosine_identical_and_disjoint():
    t = TfIdf({"a": "csv export of reports", "b": "csv export of reports", "c": "dark theme"})
    assert abs(t.cosine("a", "b") - 1.0) < 1e-9
    assert t.cosine("a", "c") == 0.0


def test_tfidf_search_ranks_best_first():
    t = TfIdf({"x": "weekly report email", "y": "dark theme toggle", "z": "email footer"})
    hits = t.search("weekly email", ["x", "y", "z"])
    assert hits[0][0] == "x" and all(h[0] != "y" for h in hits)


def test_find_refs_kinds_and_explicit_flag():
    refs = find_refs("N", "Closes BD-142 and see #45\nmentions PLAT-3 in v2.4.0\n"
                          "Evidence: interview-03.md:9", "f.md:1")
    got = {(r.target, r.kind, r.explicit) for r in refs}
    assert ("BD-142", "id", True) in got
    assert ("#45", "pr", True) in got
    assert ("PLAT-3", "id", False) in got
    assert ("v2.4.0", "version", False) in got
    assert ("interview-03.md:9", "fileline", True) in got


def test_find_refs_reports_line_numbers():
    refs = find_refs("N", "one\nRefs: BD-1", "x.md:10")
    assert refs[0].where == "x.md:11"


def test_req_pattern_and_version_normalisation():
    pat = req_pattern(("REQ", "NFR"))
    assert pat.search("see NFR-12 here").group(1) == "NFR-12"
    assert not pat.search("XREQ-1")
    assert normalize_version("Release 2.4.1") == "v2.4.1"
    assert normalize_version("2.4") == ""

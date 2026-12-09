"""Finding entities by what the evidence says, on the synthetic corpus."""
from pathlib import Path

import pytest

from cii import api, evaluate, graph, query
from cii.adapters import ADAPTERS
from cii.catalog import load_catalog
from cii.cli import main

GOLD = Path(__file__).parent.parent / "eval" / "gold.yaml"
ALL = graph.STATUSES


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    cat = load_catalog()
    s, _ = evaluate.build_corpus(evaluate.load_gold(GOLD), cat, ADAPTERS, tmp_path_factory.mktemp("corpus"))
    return s


def ids(out):
    return [r["entity"]["external_id"] for r in out["results"]]


def test_nothing_is_found_until_evidence_is_reviewed_and_the_answer_says_why(store):
    out = query.find(store, "vulnerability", ["nvd_cvss_as_published.baseScore>=9"])
    assert out["matched"] == 0 and "does not mean none exist" in out["note"]
    out = query.find(store, "vulnerability", ["nvd_cvss_as_published.baseScore>=9"], statuses=ALL)
    assert ids(out) == ["cve:CVE-1999-00001"] and "unreviewed" in out["note"] and "rule applies" in out["note"]
    cited = out["results"][0]["matched"]
    assert {c["status"] for c in cited} == {"candidate"} and all(c["assertion_id"] and c["artifact_id"] for c in cited)


def test_conditions_on_one_fact_must_hold_for_the_same_recorded_value(store):
    # The CVE has a 3.1 score rated CRITICAL and a 2.0 score rated HIGH: no single score is 2.0 and CRITICAL.
    both = ["nvd_cvss_as_published.version=2.0", "nvd_cvss_as_published.baseSeverity=CRITICAL"]
    assert query.find(store, "vulnerability", both, statuses=ALL)["matched"] == 0
    real = ["nvd_cvss_as_published.version=3.1", "nvd_cvss_as_published.baseSeverity=CRITICAL"]
    assert ids(query.find(store, "vulnerability", real, statuses=ALL)) == ["cve:CVE-1999-00001"]


def test_conditions_join_facts_from_different_sources_on_one_entity(store):
    # FRS gives the industry code, ECHO the status word; both attach to the same facility.
    out = query.find(store, "facility", ["naics_code_as_listed.code^=9999", "echo_compliance_status_as_reported~=violation"],
                     statuses=ALL)
    assert ids(out) == ["epa-frs:990000000001"]
    assert {m["source_id"] for m in out["results"][0]["matched"]} == {"epa-frs", "epa-echo"}


def test_a_value_the_source_left_out_never_matches_even_a_negation_or_zero(store):
    # Facility 2 has no inspection count. It is not "not 3" and not "under 5": it is unknown.
    for cond in ("echo_inspections_last_5_years_as_reported!=3", "echo_inspections_last_5_years_as_reported<5",
                 "echo_inspections_last_5_years_as_reported=0"):
        assert "epa-frs:990000000002" not in ids(query.find(store, "facility", [cond], statuses=ALL))
    zero = query.find(store, "facility", ["echo_formal_enforcement_actions_last_5_years_as_reported=0"], statuses=ALL)
    assert ids(zero) == ["epa-frs:990000000001"]                      # a zero the source states does match
    assert query.find(store, "facility", ["city_as_reported>5"], statuses=ALL)["matched"] == 0   # text is never a number


def test_follow_walks_edges_forwards_and_backwards_and_keeps_the_edges_walked(store):
    out = query.find(store, "vulnerability", ["nvd_status_as_published=Analyzed"], ["AFFECTS", "PRODUCED_BY"], ALL,
                     count_by="related")
    assert [(c["label"], c["entities"]) for c in out["counts"]] == [("Fictional Vendor", 1)]
    assert len(out["results"][0]["related"][0]["via"]) == 2            # one assertion per step
    cases = query.find(store, "enforcement_action", ["case_type_as_reported=Judicial"], ["~NAMED_IN"], ALL)
    assert [r["external_id"] for r in cases["results"][0]["related"]] == ["epa-frs:990000000002"]
    outcome = query.find(store, "enforcement_action", [], ["DISPOSED_AS"], ALL, count_by="related")
    assert [(c["label"], c["entities"]) for c in outcome["counts"]] == [("Final Order With Penalty", 1)]


def test_counting_by_a_fact_reports_entities_with_nothing_recorded_separately(store):
    out = query.find(store, "facility", ["zip_code_as_reported^=0000"], statuses=ALL,
                     count_by="echo_compliance_status_as_reported")
    assert out["counts"] == [{"value": "Violation Identified", "entities": 1},
                             {"value": None, "entities": 1, "meaning": "nothing recorded; not the same as none"}]


@pytest.mark.parametrize("kind,where,follow,count_by", [
    ("starship", [], [], None), ("facility", ["no operator here"], [], None), ("facility", [], ["NOT_A_PREDICATE"], None),
    ("facility", [], [], "related"), ("facility", [], ["NAMED_IN"] * 5, None),
])
def test_a_malformed_question_is_refused_not_guessed(store, kind, where, follow, count_by):
    with pytest.raises(query.QueryError):
        query.find(store, kind, where, follow, ALL, count_by=count_by)


def test_the_api_serves_reviewed_evidence_only_and_the_command_labels_candidates(store, tmp_path, capsys):
    ctx = api.Context(load_catalog(), store=store)
    status, body = api.handle(ctx, "GET", "/v2/find/vulnerability?where=nvd_cvss_as_published.baseScore%3E%3D9")
    assert status == 200 and body["data"]["matched"] == 0 and body["data"]["statuses"] == ["reviewed", "approved"]
    assert api.handle(ctx, "GET", "/v2/find/starship")[0] == 400
    assert api.handle(api.Context(load_catalog()), "GET", "/v2/find/facility")[0] == 503
    db = tmp_path / "s.sqlite"
    import sqlite3
    with sqlite3.connect(db) as copy:
        store.db.backup(copy)
    assert main(["find", "facility", "--db", str(db), "--where", "naics_code_as_listed.code^=9999"]) == 0
    assert "0 facility entities match" in capsys.readouterr().out
    main(["find", "facility", "--db", str(db), "--where", "naics_code_as_listed.code^=9999", "--include-candidates"])
    text = capsys.readouterr().out
    assert "1 facility entities match" in text and "candidate" in text and "unreviewed" in text

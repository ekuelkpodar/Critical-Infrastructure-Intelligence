"""Changes report and review commands. The checkout and every record in it are synthetic."""
import json

import pytest

from cii import api, changes, graph, regkg
from cii.catalog import load_catalog
from cii.cli import main
from cii.store import EvidenceStore


def ev(date, ident, removed=0, unit="section"):
    return {"amendment_date": date, "identifier": ident, "issue_date": date, "removed": removed,
            "substantive": 1, "unit_type": unit}


@pytest.fixture(scope="module")
def cat():
    return load_catalog()


@pytest.fixture
def checkout(tmp_path):
    root = tmp_path / "regkg"
    (root / "config").mkdir(parents=True)
    corpus = root / "data" / "corpus"
    corpus.mkdir(parents=True)
    (root / "config" / "taxonomy.json").write_text(json.dumps({"taxonomy_version": "2.0.0", "industries": []}))
    (root / "config" / "sources.json").write_text(json.dumps({"sources": []}))

    def part(stem, citation, events, links=None):
        (corpus / f"{stem}.manifest.json").write_text(json.dumps({
            "citation": citation, "counts": {"sections": 3, "section_versions": 4, "appendices": 0},
            "change_log": {"artifact_sha256": "a" * 64, "retrieved_at": "2026-12-01T00:00:00Z", "events": events}}))
        if links is not None:
            (corpus / f"{stem}.links.json").write_text(json.dumps(links))

    cand = {"citation": "99 FR 100", "document_number": "2025-00001", "action": "Final rule.",
            "publication_date": "2025-03-01", "effective_on_as_published": "2025-05-01",
            "basis": ["publication_date"], "later_documents": ["2025-00009"], "raw_artifact_sha256": "b" * 64}
    part("us-cfr-t40-pt68", "40 CFR part 68",
         [ev("2020-01-01", "68.1"), ev("2025-03-02", "68.10"), ev("2025-03-02", "68.12", removed=1),
          ev("2025-03-02", "Appendix A", unit="appendix"), ev("2025-09-09", "68.3")],
         {"proposals": [{"amendment_date": "2020-01-01", "candidates": [], "outcome_any": "log_start"},
                        {"amendment_date": "2025-03-02", "candidates": [cand], "outcome_any": "one_candidate"},
                        {"amendment_date": "2025-09-09", "candidates": [], "outcome_any": "no_candidate"}],
          "proposed_rules_naming_the_part": [
              {"citation": "99 FR 900", "document_number": "2025-00050", "action": "Proposed rule.",
               "publication_date": "2025-06-01", "comments_close_on": "2025-08-01"},
              {"citation": "90 FR 1", "document_number": "2019-00001", "publication_date": "2019-01-01"}]})
    part("us-cfr-t29-pt1910", "29 CFR part 1910",
         [ev("2025-04-04", "1910.119"), ev("2025-04-04", "1910.120"), ev("2025-05-05", "1910.38")])
    return regkg.RegKGCheckout(root)


def test_changes_in_window_with_sectors_and_unselected_candidates(cat, checkout):
    rep = changes.report(cat, checkout, "2025-01-01", sector_ids=["chem"])
    assert [(c["amendment_date"], c["part_id"]) for c in rep["changes"]] == [
        ("2025-09-09", "/us/cfr/t40/pt68"), ("2025-04-04", "/us/cfr/t29/pt1910"), ("2025-03-02", "/us/cfr/t40/pt68")]
    march = rep["changes"][2]
    assert march["units_changed"] == 3 and march["sections"] == ["68.10", "68.12"]
    assert march["appendices"] == 1 and march["removed"] == 1 and march["sectors"] == ["chem"]
    assert march["legal_effective_date"] is None
    (doc,) = march["candidate_documents"]
    assert doc["citation"] == "99 FR 100" and doc["selected"] is False and doc["later_documents"] == 1
    assert rep["changes"][0]["candidate_documents"] == []       # looked, none listed
    assert rep["changes"][1]["candidate_documents"] is None     # no link record on file: unknown
    assert [p["citation"] for p in rep["proposed_rules"]] == ["99 FR 900"] and rep["proposed_rules"][0]["binding"] is False


def test_a_section_target_only_reports_its_own_section(cat, checkout):
    chem = changes.report(cat, checkout, "2025-01-01", sector_ids=["chem"])
    osha = next(c for c in chem["changes"] if c["part_id"] == "/us/cfr/t29/pt1910")
    assert osha["sections"] == ["1910.119"] and osha["scope"] == "sections 1910.119"
    both = changes.report(cat, checkout, "2025-01-01", sector_ids=["chem", "crit-mfg"])
    dates = [c["amendment_date"] for c in both["changes"] if c["part_id"] == "/us/cfr/t29/pt1910"]
    assert dates == ["2025-05-05", "2025-04-04"]
    april = next(c for c in both["changes"] if c["amendment_date"] == "2025-04-04")
    assert april["sections"] == ["1910.119", "1910.120"] and april["sectors"] == ["chem", "crit-mfg"]


def test_window_log_start_and_absent_parts(cat, checkout):
    rep = changes.report(cat, checkout, "2019-01-01", "2020-12-31", ["chem"])
    assert len(rep["changes"]) == 1 and rep["changes"][0]["is_start_of_log"] is True
    assert "/us/cfr/t40/pt372" in rep["parts_not_held"]
    assert rep["summary"]["parts_not_held"] == len(rep["parts_not_held"]) > 0
    assert any("absent" in c for c in rep["caveats"])
    with pytest.raises(ValueError):
        changes.report(cat, checkout, "last month")


def test_packet_is_reproducible_and_tamper_evident(cat, checkout):
    a = changes.report(cat, checkout, "2025-01-01", sector_ids=["chem"])
    b = changes.report(cat, checkout, "2025-01-01", sector_ids=["chem"])
    assert a == b and changes.verify_packet(a)
    assert {e["part_id"] for e in a["evidence"]} == {"/us/cfr/t40/pt68", "/us/cfr/t29/pt1910"}
    assert all(len(e["manifest_sha256"]) == 64 for e in a["evidence"])
    a["changes"][0]["units_changed"] = 99
    assert not changes.verify_packet(a)


def test_activity_links_appear_only_once_reviewed(cat, checkout):
    store = EvidenceStore()
    aid = graph.propose_edge(store, graph.ref("provision", "/us/cfr/t40/s68.10"), "RELEVANT_TO_ACTIVITY",
                             graph.ref("activity", "chem.storage"), source_id="s", artifact_id="a",
                             evidence="synthetic", observed_at="2026-01-01", jurisdiction="US",
                             method="human", created_by="author")
    graph.propose_edge(store, graph.ref("provision", "/us/cfr/t40/s680.1"), "RELEVANT_TO_ACTIVITY",
                       graph.ref("activity", "chem.transport"), source_id="s", artifact_id="a",
                       evidence="synthetic", observed_at="2026-01-01", jurisdiction="US",
                       method="human", created_by="author")
    links = lambda: changes.report(cat, checkout, "2025-09-01", sector_ids=["chem"], store=store)["changes"][0][
        "reviewed_activity_links"]
    assert links() == []
    store.decide(aid, "reviewed", "owner")
    assert links() == [{"provision": "/us/cfr/t40/s68.10", "activity": "chem.storage", "status": "reviewed"}]


def test_api_changes(cat, checkout):
    ctx = api.Context(cat, None, checkout)
    status, body = api.handle(ctx, "GET", "/v2/changes?since=2025-01-01&sector=chem")
    assert status == 200 and body["data"]["summary"]["changes"] == 3
    assert api.handle(ctx, "GET", "/v2/changes")[0] == 400
    assert api.handle(api.Context(cat), "GET", "/v2/changes?since=2025-01-01")[0] == 503


def test_review_queue_and_decide_commands(tmp_path, capsys):
    db = str(tmp_path / "e.sqlite")
    store = EvidenceStore(db)
    fac = store.mint_entity("facility", "synthetic-frs", "SYN-1")
    aid = graph.propose_fact(store, fac, "max_quantity_lbs", 5, source_id="s", artifact_id="a", evidence="e",
                             observed_at="2026-01-01", jurisdiction="US", method="adapter:x@1", created_by="loader")
    assert main(["review-queue", "--db", db]) == 0
    assert aid in capsys.readouterr().out
    with pytest.raises(SystemExit, match="proposer"):
        main(["decide", aid, "reviewed", "--db", db, "--actor", "loader"])
    with pytest.raises(SystemExit, match="prior independent review"):
        main(["decide", aid, "approved", "--db", db, "--actor", "owner"])
    assert main(["decide", aid, "reviewed", "--db", db, "--actor", "owner", "--note", "checked"]) == 0
    with pytest.raises(SystemExit, match="differ from the reviewer"):
        main(["decide", aid, "approved", "--db", db, "--actor", "owner"])
    assert EvidenceStore(db).status(aid) == "reviewed"
    main(["review-queue", "--db", db])
    assert "0 shown of 0" in capsys.readouterr().out


def test_datasets_are_none_without_a_raw_store_and_part_of_the_packet_with_one(cat, checkout, tmp_path):
    from cii.raw import RawStore
    without = changes.report(cat, checkout, "2025-01-01")
    assert without["datasets"] is None and without["summary"]["dataset_records_in_window"] is None
    with_raw = changes.report(cat, checkout, "2025-01-01", raw=RawStore(tmp_path / "raw"))
    assert with_raw["datasets"]["targets"] == [] and "ds-cisa-kev" in with_raw["datasets"]["not_held"]
    assert with_raw["summary"]["datasets_read"] == 0 and changes.verify_packet(with_raw)
    assert with_raw["packet_sha256"] != without["packet_sha256"]

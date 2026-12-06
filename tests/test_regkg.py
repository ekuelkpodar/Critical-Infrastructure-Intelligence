"""RegKG bridge, tested against a synthetic checkout and store built here."""
import json
import os
import sqlite3

import pytest

from cii import regkg
from cii.catalog import load_catalog
from cii.coverage import sector_coverage

INDUSTRIES = sorted(
    "accounting agriculture ai alcohol automotive aviation banking biotechnology cannabis chemicals "
    "clinical-research cloud construction cosmetics cybersecurity data-brokers defense digital-assets education "
    "electricity electronics emergency-security fintech firearms food gaming healthcare healthcare-it insurance "
    "labs legal-services long-term-care maritime medical-devices mining nuclear-energy oil-gas pharmaceuticals "
    "property-finance rail robotics securities semiconductors space telecom tobacco trucking veterinary waste "
    "water".split())


@pytest.fixture(scope="module")
def cat():
    return load_catalog()


@pytest.fixture
def checkout(tmp_path, cat):
    root = tmp_path / "regkg"
    (root / "config").mkdir(parents=True)
    (root / "data" / "corpus").mkdir(parents=True)
    (root / "config" / "taxonomy.json").write_text(json.dumps({"taxonomy_version": "2.0.0", "industries": INDUSTRIES}))
    ids = sorted(s.regkg_source_id for s in cat.sources.values() if s.regkg_source_id)
    (root / "config" / "sources.json").write_text(json.dumps({"sources": [{"source_id": i} for i in ids]}))

    def part(stem, files, candidates=7):
        c = root / "data" / "corpus"
        (c / f"{stem}.manifest.json").write_text(json.dumps(
            {"counts": {"sections": 3, "section_versions": 5, "appendices": 0}}))
        for name in files:
            body = {"counts": {"candidates": candidates}} if name == "candidates" else {}
            (c / f"{stem}.{name}.json").write_text(json.dumps(body))
    part("us-cfr-t40-pt68", regkg.COMMITTED_FILES)
    part("us-cfr-t29-pt1910", regkg.COMMITTED_FILES)
    part("us-cfr-t40-pt355", ["links"])
    return regkg.RegKGCheckout(root)


def test_canonical_ids_match_regkg_form(cat):
    assert regkg.canonical_id(cat.targets["cfr-40-68"]) == "/us/cfr/t40/pt68"
    assert regkg.canonical_id(cat.targets["cfr-41-102-74"]) == "/us/cfr/t41/pt102-74"
    assert regkg.canonical_id(cat.targets["cfr-29-1910-119"]) == "/us/cfr/t29/s1910.119"
    assert regkg.part_id(cat.targets["cfr-29-1910-119"]) == "/us/cfr/t29/pt1910"
    assert regkg.canonical_id(cat.targets["ds-cisa-kev"]) is None
    ids = [regkg.canonical_id(t) for t in cat.targets.values() if t.kind.startswith("cfr")]
    assert len(ids) == len(set(ids))


def test_states_come_from_committed_records(cat, checkout):
    states = regkg.target_states(cat, checkout)
    assert states["cfr-40-68"]["state"] == "complete" and states["cfr-40-68"]["maturity"] == 3
    assert states["cfr-40-68"]["content_hash"].startswith("sha256:")
    assert states["cfr-40-355"]["state"] == "partial" and states["cfr-40-355"]["maturity"] == 2
    assert states["cfr-40-355"]["regkg"]["candidates_unreviewed"] is None  # unknown, not zero
    assert states["cfr-29-1910-119"]["state"] == "complete"  # a section is held with its part
    assert "cfr-40-372" not in states and "ds-epa-echo-facilities" not in states
    assert max(s["maturity"] for s in states.values()) <= 3

    fed = sector_coverage(cat, "chem", "2026-12-06", states)["layers"]["federal"]
    assert fed["by_state"] == {"planned": 8, "attempted": 0, "complete": 2, "partial": 1, "blocked": 0, "stale": 0}
    assert fed["relevance_review"]["candidate"] == 11  # held is not reviewed


def test_planner_separates_held_law_from_dataset_fetches(cat, checkout):
    from cii.planner import build_plan
    held = regkg.target_states(cat, checkout)
    plan = build_plan(cat, ["chem"], held)
    by = {j["locator"]: j for j in plan["jobs"]}
    assert by["title:40/part:68"]["action"] == "held" and by["title:40/part:68"]["regkg_content_hash"]
    assert by["title:40/part:355"]["action"] == "regkg_resume"
    assert by["title:40/part:372"]["action"] == "regkg_ingest"
    assert by["facility-search"]["action"] == "fetch" and by["facility-search"]["executor"] == "cii"
    assert plan["actions"] == {"held": 2, "regkg_resume": 1, "regkg_ingest": 3, "regkg_unknown": 0, "fetch": 5}
    assert plan["est_requests"] == 5  # datasets only; this platform never fetches law
    assert plan["plan_hash"] == build_plan(cat, ["chem"], regkg.target_states(cat, checkout))["plan_hash"]
    blind = build_plan(cat, ["chem"])
    assert blind["actions"]["regkg_unknown"] == 6 and blind["plan_hash"] != plan["plan_hash"]


def test_status_report(cat, checkout):
    r = regkg.status_report(cat, checkout)
    assert r["cfr_targets"] == 45 and r["held"] == 4 and r["regkg_parts_on_file"] == 3
    assert "/us/cfr/t40/pt372" in r["not_held"]
    assert r["unknown_regkg_source_ids"] == [] and r["store_read"] is False


def test_industry_map(cat, checkout):
    m = regkg.load_industry_map(cat, checkout)
    assert len(m["industries"]) == 50 and m["status"] == "unreviewed"
    assert m["by_sector"]["it"] == ["ai", "cloud", "cybersecurity", "healthcare-it", "semiconductors"]
    assert m["sectors_without_industry"] == ["dams"]
    assert "mining" in m["unmapped_industries"]


def test_industry_map_detects_drift(cat, checkout):
    tax = checkout.path / "config" / "taxonomy.json"
    tax.write_text(json.dumps({"taxonomy_version": "2.1.0", "industries": INDUSTRIES[1:] + ["drones"]}))
    with pytest.raises(ValueError) as e:
        regkg.load_industry_map(cat, checkout)
    text = str(e.value)
    assert "checkout has 2.1.0" in text and "drones is not mapped" in text and "accounting is not a RegKG" in text


def test_store_is_read_only_and_only_counts_leave(tmp_path):
    path = tmp_path / "canonical.sqlite"
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE provisions (id TEXT PRIMARY KEY, kind TEXT, title TEXT, part TEXT);
        CREATE TABLE provision_versions (id TEXT PRIMARY KEY, provision_id TEXT, text TEXT);
        CREATE TABLE assertions (id TEXT PRIMARY KEY, provision_version_id TEXT);
        CREATE TABLE review_events (id INTEGER PRIMARY KEY, assertion_id TEXT, to_status TEXT);
        CREATE VIEW assertion_status AS SELECT a.id AS assertion_id,
          (SELECT e.to_status FROM review_events e WHERE e.assertion_id = a.id ORDER BY e.id DESC LIMIT 1) AS status
          FROM assertions a;
        INSERT INTO provisions VALUES ('/us/cfr/t99/pt1','part','99','1'), ('/us/cfr/t99/s1.1','section','99','1'),
                                      ('/us/cfr/t99/s1.2','section','99','1');
        INSERT INTO provision_versions VALUES ('v1','/us/cfr/t99/s1.1','synthetic text');
        INSERT INTO assertions VALUES ('a1','v1'), ('a2','v1');
        INSERT INTO review_events (assertion_id, to_status) VALUES ('a1','candidate'), ('a2','candidate'), ('a2','reviewed');
    """)
    con.commit()
    con.close()
    before = path.read_bytes()
    counts = regkg.store_counts(path)
    assert counts == {"/us/cfr/t99/pt1": {"sections": 2, "assertions": {"candidate": 1, "reviewed": 1}}}
    assert "synthetic text" not in json.dumps(counts)
    assert path.read_bytes() == before
    with pytest.raises(FileNotFoundError):
        regkg.store_counts(tmp_path / "missing.sqlite")
    assert not (tmp_path / "missing.sqlite").exists()


@pytest.mark.skipif(not os.environ.get("CII_REGKG_DIR"), reason="set CII_REGKG_DIR to check against a real RegKG checkout")
def test_against_real_checkout(cat):
    co = regkg.RegKGCheckout(os.environ["CII_REGKG_DIR"])
    regkg.load_industry_map(cat, co)
    assert regkg.status_report(cat, co)["unknown_regkg_source_ids"] == []

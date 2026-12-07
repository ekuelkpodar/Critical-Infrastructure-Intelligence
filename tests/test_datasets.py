"""Loading held dataset copies and reporting what is new. Every record is synthetic."""
import json

import pytest

from cii import datasets, graph
from cii.adapters import ADAPTERS
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

from test_adapters import BODY, FDA, Api


class Kev:
    """Serves the KEV feed, which the test may change between fetches."""

    def __init__(self):
        self.doc = json.loads(BODY)

    def get(self, url, hosts, max_bytes, headers=None):
        self.doc["count"] = len(self.doc["vulnerabilities"])
        return Response(200, json.dumps(self.doc).encode(), url)


@pytest.fixture
def held(tmp_path):
    cat, raw, feed, now = load_catalog(), RawStore(tmp_path / "raw"), Kev(), {"t": "2026-01-03T00:00:00+00:00"}
    kev = Collector(cat, raw, feed, ADAPTERS, live=True, clock=lambda: now["t"])
    fda = Collector(cat, raw, Api(), ADAPTERS, live=True, env={}, clock=lambda: now["t"])
    assert kev.collect("ds-cisa-kev")["state"] == fda.collect("ds-openfda-enforcement")["state"] == "complete"
    return cat, raw, feed, kev, now


def load(cat, raw, store, target):
    return datasets.load(store, cat, raw, ADAPTERS, target, created_by="test-loader")


def test_kev_becomes_entities_and_candidate_edges_that_cite_the_artifact(held):
    cat, raw, *_ = held
    store = EvidenceStore()
    r = load(cat, raw, store, "ds-cisa-kev")
    assert r["records"] == 2 and r["status"] == "candidate" and r["entities_touched"] == 5  # 2 CVEs, 2 products, 1 vendor
    vuln = store.mint_entity("vulnerability", "cve", "CVE-1999-00001")
    near = graph.neighborhood(store, vuln, depth=2, statuses=graph.STATUSES)
    assert {e["predicate"] for e in near["edges"]} == {"AFFECTS", "PRODUCED_BY"}
    assert all(e["status"] == "candidate" and raw.get(e["artifact_id"]) for e in near["edges"])
    assert graph.neighborhood(store, vuln)["edges"] == []         # unreviewed edges stay hidden by default
    facts = {f.key: f.value for f in graph.facts_for(store, vuln, statuses=graph.STATUSES)}
    assert facts["listed_in_cisa_kev_on"] == "2026-01-01" and facts["cisa_due_date"] == "2026-01-22"
    assert not store.db.execute("SELECT 1 FROM assertion WHERE subject LIKE 'provision:%' OR object LIKE 'provision:%'").fetchone()


def test_loading_twice_adds_nothing_and_a_changed_record_is_proposed_beside_the_old(held):
    cat, raw, feed, kev, now = held
    store = EvidenceStore()
    first = load(cat, raw, store, "ds-cisa-kev")
    again = load(cat, raw, store, "ds-cisa-kev")
    assert again["assertions_proposed"] == 0 and again["records_unchanged_and_skipped"] == 2
    feed.doc["vulnerabilities"][1]["dueDate"] = "2026-02-01"
    now["t"] = "2026-01-05T00:00:00+00:00"
    assert kev.collect("ds-cisa-kev")["changed"] is True
    third = load(cat, raw, store, "ds-cisa-kev")
    assert third["records_unchanged_and_skipped"] == 1 and third["assertions_proposed"] > 0
    vuln = store.mint_entity("vulnerability", "cve", "CVE-1999-00002")
    dues = [json.loads(r["object"]) for r in store.db.execute(
        "SELECT object FROM assertion WHERE subject = ? AND predicate = 'cisa_due_date' ORDER BY observed_at", (vuln,))]
    assert dues == ["2026-01-23", "2026-02-01"]                     # the earlier assertion is kept
    assert first["assertions_proposed"] > 0


def test_recalls_name_the_firm_neutrally_and_leave_out_status(held):
    cat, raw, *_ = held
    store = EvidenceStore()
    r = load(cat, raw, store, "ds-openfda-enforcement")
    assert r["records"] == 6
    preds = {row[0] for row in store.db.execute("SELECT DISTINCT predicate FROM assertion")}
    assert "NAMED_IN" in preds and not {"ALLEGED_IN", "FOUND_IN", "DISPOSED_AS"} & preds
    assert not any("status" in p or "termination" in p for p in preds)
    assert FDA["drug"]["results"][0]["status"] == "Terminated"      # it was there to be left out
    assert store.db.execute("SELECT COUNT(*) FROM entity WHERE kind = 'recall'").fetchone()[0] == 6  # one has no number


def test_nothing_is_loaded_without_a_held_copy(tmp_path):
    with pytest.raises(LookupError):
        datasets.load(EvidenceStore(), load_catalog(), RawStore(tmp_path), ADAPTERS, "ds-cisa-kev", created_by="t")


def test_changes_lists_records_by_the_sources_own_date_per_sector(held):
    cat, raw, *_ = held
    out = datasets.changes(cat, raw, ADAPTERS, "2026-01-02", None, ["it", "health", "energy"])
    by = {t["target_id"]: t for t in out["targets"]}
    k = by["ds-cisa-kev"]
    assert k["sectors"] == ["it"] and k["records_held"] == 2 and [i["id"] for i in k["items"]] == ["CVE-1999-00002"]
    assert k["not_in_the_previous_fetch"] is None and k["review_status"] == "unreviewed"
    assert by["ds-openfda-enforcement"]["records_in_window"] == 0 and by["ds-openfda-enforcement"]["sectors"] == ["health"]
    assert "not an alert" in by["ds-openfda-enforcement"]["caveat"].lower()
    assert "ds-eia-open-data" in out["not_held"]                    # never fetched: absent, not unchanged


def test_a_later_fetch_says_what_was_not_there_before(held):
    cat, raw, feed, kev, now = held
    feed.doc["vulnerabilities"].append({**feed.doc["vulnerabilities"][0], "cveID": "CVE-1999-00003",
                                        "dateAdded": "2026-01-04"})
    now["t"] = "2026-01-05T00:00:00+00:00"
    kev.collect("ds-cisa-kev")
    (k,) = [t for t in datasets.changes(cat, raw, ADAPTERS, "2026-01-01", "2026-01-03", ["it"])["targets"]]
    assert k["not_in_the_previous_fetch"] == {"previous_retrieved_at": "2026-01-03T00:00:00+00:00", "count": 1,
                                              "ids": ["CVE-1999-00003"]}
    assert [i["id"] for i in k["items"]] == ["CVE-1999-00002", "CVE-1999-00001"]   # the window still applies

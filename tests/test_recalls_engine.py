"""The recall engine, and the two sectors that read it. Synthetic records only."""
import json
from pathlib import Path

import pytest

from cii import datasets, graph, modules, ontology, query
from cii.adapters import ADAPTERS
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

FDA = json.loads((Path(__file__).parent / "fixtures" / "synthetic_openfda.json").read_text())
ALL = graph.STATUSES
TARGET = "ds-openfda-enforcement"


class Site:
    def get(self, url, hosts, max_bytes, headers=None):
        (category,) = [c for c in FDA if f"/{c}/" in url]
        return Response(200, json.dumps(FDA[category]).encode(), url)


@pytest.fixture()
def store(tmp_path):
    cat, raw, store = load_catalog(), RawStore(tmp_path), EvidenceStore()
    Collector(cat, raw, Site(), ADAPTERS, live=True, sleep=lambda s: None).collect(TARGET)
    datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")
    return store


def test_the_engine_owns_the_source_and_the_recall_kind_and_claims_no_sector():
    mods = modules.load_all()
    engine = mods["recalls"]
    assert engine.kind == "engine" and not engine.sector_ids and not engine.consumes
    assert modules.owner("openfda").module_id == "recalls" and ontology.ACTIVE.kinds["recall"] == "recalls"
    (binding,) = engine.datasets
    assert binding.not_compared == ("status", "termination_date") and "Not an alert" in binding.caveat
    assert modules.check(load_catalog()) == []
    for sector in ("health", "food-ag"):
        assert "openfda" in mods[sector].consumes
        assert not [b for b in mods[sector].datasets if b.source_id == "openfda"]      # read, never bound again
    assert "recall" not in mods["health"].ontology.kinds and "hospital_listing" in mods["health"].schemas


def test_healthcares_recall_questions_keep_their_names_and_leave_food_to_food_and_agriculture(store):
    health = modules.load_all()["health"]
    asked = {a.analytic_id: a for a in health.analytics if a.kind == "recall"}
    assert set(asked) == {"recalls-by-classification", "recalls-by-product-type", "recalls-by-firm"}
    a = asked["recalls-by-classification"]
    out = query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
    assert out["matched"] == 4 and {c["value"]: c["entities"] for c in out["counts"]} == {"Class II": 4}
    for q in asked.values():
        assert q.where == ("category!=food",) and "food reports are left to Food and Agriculture" in q.caveat
    types = asked["recalls-by-product-type"]
    kinds = query.find(store, types.kind, types.where, types.follow, ALL, 10, types.count_by, sources=types.sources)
    assert "Food" not in {c["value"] for c in kinds["counts"]}


def test_food_and_agriculture_counts_food_reports_only_and_never_their_status(store):
    food = modules.load_all()["food-ag"]
    asked = {a.analytic_id: a for a in food.analytics if a.kind == "recall"}
    assert set(asked) == {"food-recall-reports-by-classification", "food-recall-reports-by-voluntary-or-mandated",
                          "food-recall-reports-by-firm-state"}
    for a in asked.values():
        assert a.sources == ("openfda",) and a.where == ("category=food",) and a.count_by and not a.follow
        assert "not the recall list" in a.caveat and "Not an alert" in a.caveat and "status is never loaded" in a.caveat
        assert "says nothing about fault" in a.caveat and "USDA" in a.caveat
        assert "firm" not in a.count_by or a.count_by == "firm_state_as_reported"      # no question counts by named firm
    def run(aid):
        a = asked[aid]
        return query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
    by_class = run("food-recall-reports-by-classification")
    assert by_class["matched"] == 2 and {c["value"]: c["entities"] for c in by_class["counts"]} == {"Class II": 2}
    assert {c["value"]: c["entities"] for c in run("food-recall-reports-by-firm-state")["counts"]} == {"ZZ": 2}
    # One of the two food reports gives no voluntary-or-mandated wording: it is counted apart, not under a guess.
    assert {c["value"]: c["entities"] for c in run("food-recall-reports-by-voluntary-or-mandated")["counts"]} == {"Voluntary: Firm initiated": 1, None: 1}
    a = asked["food-recall-reports-by-classification"]
    assert query.find(store, a.kind, a.where, a.follow, limit=10, count_by=a.count_by, sources=a.sources)["matched"] == 0   # unreviewed: hidden by default
    preds = {row[0] for row in store.db.execute("SELECT DISTINCT predicate FROM assertion")}
    assert not any("status" in p or "termination" in p for p in preds)

"""Graph and chemical prototype tests on synthetic records only."""
import json
from pathlib import Path

import pytest

from cii import graph
from cii.assess import Condition, Rule, assess
from cii.chem import ExternalId, load_facility_records
from cii.store import EvidenceStore

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "synthetic_chem_facilities.json").read_text())
PROV = dict(source_id="synthetic-source", artifact_id="sha256:synthetic", observed_at="2026-01-01",
            created_by="loader:synthetic", method="adapter:synthetic@1")


@pytest.fixture
def store():
    s = EvidenceStore()
    s.summary = load_facility_records(s, FIXTURE["facilities"], **PROV)
    return s


def eid(store, kind, ns, value):
    return store.mint_entity(kind, ns, value)


def test_load_is_idempotent_and_everything_is_a_candidate(store):
    again = load_facility_records(store, FIXTURE["facilities"], **PROV)
    assert again == store.summary
    n = store.db.execute("SELECT COUNT(*) FROM assertion").fetchone()[0]
    assert n == store.summary["assertions"]
    assert {r[0] for r in store.db.execute("SELECT status FROM assertion_status")} == {"candidate"}
    assert store.db.execute("SELECT COUNT(*) FROM assertion WHERE predicate = 'RELEVANT_TO_ACTIVITY'").fetchone()[0] == 0


def test_shared_entities_are_minted_once(store):
    n = store.db.execute("SELECT COUNT(*) FROM entity WHERE kind = 'chemical'").fetchone()[0]
    assert n == 2  # Testium chloride appears at both plants
    org = eid(store, "organization", "synthetic-org", "ORG-900")
    ops = store.db.execute("SELECT COUNT(*) FROM assertion WHERE subject = ? AND predicate = 'OPERATES'", (org,))
    assert ops.fetchone()[0] == 2


def test_every_edge_cites_its_artifact_and_record(store):
    for r in store.db.execute("SELECT * FROM assertion"):
        assert r["artifact_id"] == "sha256:synthetic" and r["source_id"] == "synthetic-source"
        ev = json.loads(r["evidence"])
        assert ev["record_index"] in (0, 1) and ev["fragment"]


def test_default_neighborhood_hides_unreviewed_edges(store):
    fac = eid(store, "facility", "synthetic-frs", "SYN-0001")
    assert graph.neighborhood(store, fac)["edges"] == []
    everything = graph.neighborhood(store, fac, statuses=graph.STATUSES)
    assert {e["status"] for e in everything["edges"]} == {"candidate"}
    assert {e["predicate"] for e in everything["edges"]} >= {"OPERATES", "HAS_PROCESS", "LOCATED_IN", "SUPPLIES"}

    edge = next(e for e in everything["edges"] if e["predicate"] == "OPERATES")
    store.decide(edge["assertion_id"], "reviewed", "owner")
    shown = graph.neighborhood(store, fac)
    assert [e["predicate"] for e in shown["edges"]] == ["OPERATES"] and shown["edges"][0]["status"] == "reviewed"


def test_traversal_reaches_the_other_plant_through_shared_nodes_and_is_bounded(store):
    fac = eid(store, "facility", "synthetic-frs", "SYN-0001")
    other = eid(store, "facility", "synthetic-frs", "SYN-0002")
    ids = lambda d: {n["id"] for n in graph.neighborhood(store, fac, depth=d, statuses=graph.STATUSES)["nodes"]}
    assert other not in ids(1) and other in ids(2)
    tiny = graph.neighborhood(store, fac, depth=2, statuses=graph.STATUSES, limit=3)
    assert len(tiny["edges"]) == 3 and tiny["truncated"]
    for bad in ({"depth": 4}, {"limit": 501}, {"statuses": ("verified",)}):
        with pytest.raises(graph.GraphError):
            graph.neighborhood(store, fac, **bad)


def test_allegation_finding_and_outcome_stay_separate(store):
    fac = eid(store, "facility", "synthetic-frs", "SYN-0001")
    case = eid(store, "enforcement_action", "synthetic-case", "C-1")
    preds = lambda s: {r[0] for r in store.db.execute("SELECT predicate FROM assertion WHERE subject = ?", (s,))}
    assert {"ALLEGED_IN", "NAMED_IN", "INSPECTED_BY"} <= preds(fac)
    assert "FOUND_IN" not in preds(fac)  # an allegation and an inspection are not a finding
    row = store.db.execute("SELECT object FROM assertion WHERE subject = ? AND predicate = 'DISPOSED_AS'", (case,))
    assert row.fetchone()[0] == "literal:dismissed"


def test_vocabulary_is_enforced(store):
    fac = eid(store, "facility", "synthetic-frs", "SYN-0001")
    org = eid(store, "organization", "synthetic-org", "ORG-900")
    edge = dict(source_id="s", artifact_id="a", evidence="e", observed_at="2026-01-01", jurisdiction="US",
                created_by="x")
    with pytest.raises(graph.GraphError, match="does not connect"):
        graph.propose_edge(store, fac, "OPERATES", org, method="human", **edge)
    with pytest.raises(graph.GraphError, match="unknown predicate"):
        graph.propose_edge(store, org, "COMPLIES_WITH", fac, method="human", **edge)
    with pytest.raises(graph.GraphError, match="unknown entity"):
        graph.propose_edge(store, "ent-facility-nope", "LOCATED_IN", "jurisdiction:US-ZZ", method="human", **edge)
    prov = graph.ref("provision", "/us/cfr/t99/pt900")
    with pytest.raises(graph.GraphError, match="only a person"):
        graph.propose_edge(store, prov, "RELEVANT_TO_ACTIVITY", "activity:chem.storage", method="adapter:x@1", **edge)
    assert graph.propose_edge(store, prov, "RELEVANT_TO_ACTIVITY", "activity:chem.storage", method="human", **edge)
    with pytest.raises(ValueError, match="name is not identity"):
        store.mint_entity("facility", "", "Synthetic Test Plant Alpha")


def test_bad_record_loads_nothing():
    s = EvidenceStore()
    bad = FIXTURE["facilities"] + [{"facility": {"namespace": "synthetic-frs", "value": "SYN-3"}, "risk_score": 9}]
    with pytest.raises(ValueError):
        load_facility_records(s, bad, **PROV)
    assert s.db.execute("SELECT COUNT(*) FROM entity").fetchone()[0] == 0


def test_facts_reach_the_assessment_engine_only_after_review(store):
    """The rule is synthetic. Shows the unknown -> applicable path as facts are reviewed."""
    rule = Rule(rule_id="synthetic", provision="/us/cfr/t99/pt900", review_status="approved", jurisdiction="US",
                effective_from="2020-01-01", conditions=(Condition(fact_key="max_quantity_lbs", op="ge", value=10000),))
    proc = eid(store, "process", "synthetic-frs-process", "SYN-0001/storage-tank-1")
    run = lambda: assess(rule, proc, graph.facts_for(store, proc), "2026-06-01", "US")
    assert run().outcome == "unknown" and run().missing_facts == ("max_quantity_lbs",)
    aid = store.db.execute("SELECT assertion_id FROM assertion WHERE kind = 'fact' AND subject = ?", (proc,)).fetchone()[0]
    store.decide(aid, "reviewed", "owner")
    assert run().outcome == "applicable"
    # The reactor's quantity was not reported, so no fact exists and the answer stays unknown.
    reactor = eid(store, "process", "synthetic-frs-process", "SYN-0001/reactor-a")
    assert assess(rule, reactor, graph.facts_for(store, reactor, graph.STATUSES), "2026-06-01", "US").outcome == "unknown"

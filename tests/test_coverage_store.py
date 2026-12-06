import sqlite3

import pytest

from cii.catalog import load_catalog
from cii.coverage import sector_coverage
from cii.store import EvidenceStore, ReviewError

ASSERTION = dict(
    kind="relevance", subject="target:cfr-40-68", predicate="RELEVANT_TO_ACTIVITY", object="chem.storage",
    source_id="ecfr", artifact_id="sha256:test-fixture", evidence="synthetic test quote",
    observed_at="2026-12-01", jurisdiction="US", method="human", created_by="alice",
)


@pytest.fixture(scope="module")
def cat():
    return load_catalog()


def test_baseline_coverage_has_explicit_denominators(cat):
    r = sector_coverage(cat, "chem", "2026-12-06")
    fed = r["layers"]["federal"]
    assert fed["selected_targets"] == 11
    assert fed["by_state"]["planned"] == 11 and fed["percent_complete"] == 0.0
    assert fed["by_maturity"]["L1"] == 11
    state = r["layers"]["state"]
    assert state["selected_targets"] == 0 and state["percent_complete"] is None
    assert state["scope_status"] == "not_selected"
    assert r["known_gaps"]


def test_recorded_states_change_coverage(cat):
    store = EvidenceStore()
    store.record_target("cfr-40-68", "attempted", 1)
    store.record_target("cfr-40-68", "complete", 2, content_hash="sha256:abc")
    store.record_target("ds-epa-echo-facilities", "blocked", 1, note="terms not approved")
    fed = sector_coverage(cat, "chem", "2026-12-06", store.target_states())["layers"]["federal"]
    assert fed["by_state"]["complete"] == 1 and fed["by_state"]["blocked"] == 1
    assert fed["percent_complete"] == round(100 / 11, 1)
    assert fed["by_maturity"]["L2"] == 1


def test_complete_requires_content_hash():
    with pytest.raises(ValueError, match="content hash"):
        EvidenceStore().record_target("cfr-40-68", "complete", 2)


def test_review_needs_three_distinct_actors():
    store = EvidenceStore()
    aid = store.propose(**ASSERTION)
    assert store.status(aid) == "candidate"
    with pytest.raises(ReviewError, match="prior independent review"):
        store.decide(aid, "approved", "bob")
    with pytest.raises(ReviewError, match="proposer"):
        store.decide(aid, "reviewed", "alice")
    store.decide(aid, "reviewed", "bob")
    with pytest.raises(ReviewError, match="differ from the reviewer"):
        store.decide(aid, "approved", "bob")
    with pytest.raises(ReviewError, match="proposer"):
        store.decide(aid, "approved", "alice")
    store.decide(aid, "approved", "carol")
    assert store.status(aid) == "approved"
    assert [h["actor"] for h in store.get(aid)["history"]] == ["bob", "carol"]
    with pytest.raises(ReviewError, match="already approved"):
        store.decide(aid, "rejected", "dave")


def test_assertion_requires_provenance_and_is_content_addressed():
    store = EvidenceStore()
    with pytest.raises(ValueError, match="evidence"):
        store.propose(**{**ASSERTION, "evidence": " "})
    assert store.propose(**ASSERTION) == store.propose(**ASSERTION)
    assert store.propose(**{**ASSERTION, "object": "chem.transport"}) != store.propose(**ASSERTION)


def test_store_is_append_only(tmp_path):
    path = str(tmp_path / "e.sqlite")
    store = EvidenceStore(path)
    aid = store.propose(**ASSERTION)
    store.decide(aid, "reviewed", "bob")
    store.record_target("cfr-40-68", "attempted", 1)
    store = EvidenceStore(path)  # reopen: triggers persist
    for sql in ("UPDATE assertion SET evidence = 'x'", "DELETE FROM assertion",
                "UPDATE review_event SET decision = 'approved'", "DELETE FROM review_event",
                "DELETE FROM target_event"):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            store.db.execute(sql)
    assert store.status(aid) == "reviewed"

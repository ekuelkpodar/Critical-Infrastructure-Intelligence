"""EPA FRS adapter and the chemical module's binding. Every record is synthetic."""
import json
from pathlib import Path

import pytest

from cii import datasets, graph
from cii.adapters import ADAPTERS
from cii.adapters.epa_frs import BASE
from cii.catalog import load_catalog
from cii.collect import Collector, Response, check_url
from cii.raw import RawStore
from cii.store import EvidenceStore

BODY = (Path(__file__).parent / "fixtures" / "synthetic_frs.json").read_bytes()
MOVED = "https://frs-public.epa.gov/ords/frs_public2/frs_rest_services.get_facilities"


class Frs:
    def __init__(self, body=BODY):
        self.body, self.calls = body, []

    def get(self, url, hosts, max_bytes, headers=None):
        check_url(url, hosts)
        self.calls.append(url)
        return Response(200, self.body, url)


def collect(tmp_path, transport):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, transport, ADAPTERS, live=True).collect("ds-epa-frs-facilities")


def test_one_bounded_request_on_the_documented_host_and_its_redirect_target_is_allowed(tmp_path):
    api = Frs()
    cat, raw, r = collect(tmp_path, api)
    assert r["state"] == "complete" and r["requests_made"] == 1
    assert api.calls[0].startswith(BASE + "?") and "state_abbr=DE" in api.calls[0] and "output=JSON" in api.calls[0]
    check_url(MOVED, cat.sources["epa-frs"].hosts)             # where EPA redirects the documented host
    assert "non-commercial" in cat.sources["epa-frs"].use_limit


def test_records_keep_listed_fields_and_both_program_shapes(tmp_path):
    _, _, r = collect(tmp_path, Frs())
    a, b = r["records"]
    assert a["RegistryId"] == "990000000001" and a["StateAbbr"] == "ZZ" and "note" not in a
    assert [p["ProgramSystemAcronym"] for p in a["programs"]] == ["RCRAINFO", "TRIS"]      # sorted, so stable
    assert b["programs"] == [{"ProgramSystemAcronym": "TRIS", "ProgramSystemId": "00000ZZTST2"}]
    assert "SupplementalLocation" not in b and "CityName" not in b                          # absent stays absent


@pytest.mark.parametrize("broken", [
    b'{"FRSFacility": []}',                                                       # no Results wrapper
    b'{"Results": {"Facilities": []}}',                                           # a different envelope: refused, not guessed
    b'{"Results": {"FRSFacility": [{"FacilityName": "x"}]}}',                     # no RegistryId
    b'{"Results": {"FRSFacility": [{"RegistryId": "abc", "FacilityName": "x"}]}}',
    b'{"Results": {"FRSFacility": [{"RegistryId": "990000000001", "FacilityName": "x"},'
    b' {"RegistryId": "990000000001", "FacilityName": "y"}]}}',                   # repeated id
    b'<html>moved</html>',
])
def test_an_unexpected_answer_is_refused_whole(tmp_path, broken):
    with pytest.raises(ValueError):
        collect(tmp_path, Frs(broken))


def test_facilities_load_as_identity_only_candidates(tmp_path):
    cat, raw, _ = collect(tmp_path, Frs())
    store = EvidenceStore()
    r = datasets.load(store, cat, raw, ADAPTERS, "ds-epa-frs-facilities", created_by="test-loader")
    assert r["records"] == 2 and r["status"] == "candidate"
    fac = store.mint_entity("facility", "epa-frs", "990000000001")
    edges = graph.neighborhood(store, fac, statuses=graph.STATUSES)["edges"]
    assert [(e["predicate"], e["object"], e["status"]) for e in edges] == [("LOCATED_IN", "jurisdiction:US-ZZ", "candidate")]
    facts = [(f.key, f.value) for f in graph.facts_for(store, fac, statuses=graph.STATUSES)]
    listed = sorted(v["program"] for k, v in facts if k == "listed_under_program_id")
    assert listed == ["RCRAINFO", "TRIS"]
    preds = {row[0] for row in store.db.execute("SELECT DISTINCT predicate FROM assertion")}
    assert not preds & {"SAME_AS", "HANDLES", "HOLDS_PERMIT", "RELEVANT_TO_ACTIVITY"}   # identity only; no judgement
    again = datasets.load(store, cat, raw, ADAPTERS, "ds-epa-frs-facilities", created_by="test-loader")
    assert again["assertions_proposed"] == 0


def test_changes_reports_frs_for_every_sector_that_names_it_and_admits_it_has_no_dates(tmp_path):
    cat, raw, _ = collect(tmp_path, Frs())
    (t,) = datasets.changes(cat, raw, ADAPTERS, "2000-01-01", None, ["chem", "water"])["targets"]
    assert t["sectors"] == ["chem", "water"] and t["records_held"] == 2
    assert t["records_in_window"] == 0 and t["records_without_a_usable_date"] == 2
    assert "Research use only" in t["caveat"]

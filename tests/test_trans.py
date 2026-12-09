"""The Transportation module on BTS NTAD Aviation Facilities, with synthetic records only."""
import copy
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.adapters.bts_ntad import FIELDS
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "synthetic_bts_aviation.json").read_text())
ALL = graph.STATUSES
TARGET = "ds-bts-ntad"


class Site:
    def __init__(self, doc=None):
        self.doc, self.calls = FIXTURE if doc is None else doc, []

    def get(self, url, hosts, max_bytes, headers=None):
        q = parse_qs(urlsplit(url).query)
        self.calls.append((url, q, list(hosts)))
        return Response(200, json.dumps(self.doc[q["returnCountOnly"][0]]).encode(), url)


def collect(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True, sleep=lambda s: None).collect(TARGET)


def loaded(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    store = EvidenceStore()
    return cat, raw, store, datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")


def test_a_count_then_the_rows_for_one_state_public_use_only_and_no_positions(tmp_path):
    site = Site()
    cat, raw, r = collect(tmp_path, site)
    (u1, q1, hosts), (u2, q2, _) = site.calls
    assert urlsplit(u1).netloc == "services.arcgis.com" == hosts[0] and "/xOi1kZaI0eWDREZv/" in u1
    assert urlsplit(u2).path.endswith("/NTAD_Aviation_Facilities/FeatureServer/0/query")
    assert q1["where"] == q2["where"] == ["STATE_CODE='DE' AND FACILITY_USE_CODE='PU'"]
    assert q2["outFields"][0].split(",") == list(FIELDS) and q2["returnGeometry"] == ["false"]
    never = ("LAT", "LONG", "ELEV", "PHONE", "FUEL", "MIL", "INSPECT", "LGT")
    assert not [f for f in FIELDS if f.startswith(never)]
    assert r["state"] == "complete" and r["requests_made"] == 2
    src = cat.sources["bts"]
    assert "non-commercial" in src.use_limit and list(src.hosts) == ["services.arcgis.com"]
    recs = datasets.held_copy(cat, raw, ADAPTERS, TARGET)["records"]
    assert [x["SITE_NO"] for x in recs] == ["99001.", "99001.1", "99002.", "99003."]
    assert all(set(x) <= {*FIELDS, "record_index"} for x in recs) and "TWR_TYPE_CODE" not in recs[3]


def change(fn):
    def apply():
        doc = copy.deepcopy(FIXTURE)
        fn(doc)
        return doc
    return apply


@pytest.mark.parametrize("make", [
    change(lambda d: d["true"].update(count=5)),                                        # a page cut short
    change(lambda d: d["true"].update(count=True)),
    change(lambda d: d["false"]["features"][0]["attributes"].update(SITE_NO="x")),
    change(lambda d: d["false"]["features"][1]["attributes"].update(SITE_NO="99001.")),  # the same site twice
    change(lambda d: d["false"]["features"][0]["attributes"].update(STATE_CODE="PA")),
    change(lambda d: d["false"]["features"][0]["attributes"].update(FACILITY_USE_CODE="PR")),  # a private-use site
    change(lambda d: d["false"]["features"][0]["attributes"].pop("ARPT_NAME")),
    change(lambda d: d["false"].pop("features")),
])
def test_an_unexpected_response_is_refused_whole(tmp_path, make):
    try:
        state = collect(tmp_path, Site(make()))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"


def test_facilities_are_candidates_with_faa_codes_and_no_position_or_contact(tmp_path):
    cat, raw, store, r = loaded(tmp_path)
    assert r["records"] == 4 and r["status"] == "candidate"
    assert datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")["assertions_proposed"] == 0
    one = store.mint_entity("facility", "faa-site", "99001.")
    facts = {f.key: f.value for f in graph.facts_for(store, one, statuses=ALL)}
    assert facts["part_139_type_code_as_reported"] == "I A" and facts["faa_location_id_as_reported"] == "ZZ1"
    assert graph.facts_for(store, one) == [] and graph.neighborhood(store, one, statuses=ALL)["edges"] == []
    two = {f.key for f in graph.facts_for(store, store.mint_entity("facility", "faa-site", "99001.1"), statuses=ALL)}
    assert "part_139_type_code_as_reported" not in two and "icao_id_as_reported" not in two
    text = " ".join(str(v) for row in store.db.execute("SELECT * FROM assertion").fetchall() for v in row)
    assert "NEVER READ" not in text and "LAT_DECIMAL" not in text
    schema = modules.load_all()["trans"].schemas["aviation_facility"]
    with pytest.raises(ValueError):
        schema(SITE_NO="99001.", ARPT_NAME="X", LAT_DECIMAL=0.0)                 # a position cannot arrive by accident
    b = modules.binding("bts")
    assert "does not say which rules apply" in b.caveat and modules.owner("bts").module_id == "trans"


def test_the_sectors_questions_answer_from_bts_records_only(tmp_path):
    _, _, store, _ = loaded(tmp_path)
    trans = modules.load_all()["trans"]
    def run(aid):
        a = next(x for x in trans.analytics if x.analytic_id == aid)
        assert a.sources == ("bts",) and "pilot sample" in a.caveat
        return query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
    counts = lambda aid: {c["value"]: c["entities"] for c in run(aid)["counts"]}
    assert counts("aviation-facilities-by-site-type") == {"A": 3, "H": 1}
    assert counts("aviation-facilities-by-ownership-type") == {"PU": 3, "PR": 1}
    assert counts("aviation-facilities-by-tower-type") == {"NON-ATCT": 2, "ATCT": 1, None: 1}
    assert counts("aviation-facilities-by-part-139-code") == {"I A": 1, None: 3}
    assert sorted(r["entity"]["external_id"] for r in run("operational-public-use-airports")["results"]) == [
        "faa-site:99001.", "faa-site:99001.1"]

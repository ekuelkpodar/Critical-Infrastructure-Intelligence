"""The Government Facilities module on GSA inventory counts, with a synthetic fixture only."""
import json
import urllib.parse
from pathlib import Path

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

DOC = json.loads((Path(__file__).parent / "fixtures" / "synthetic_gsa_counts.json").read_text())
ALL = graph.STATUSES
TARGET = "ds-gsa-iolp-counts"
SITE_DETAIL = ("STREET_ADDRESS", "CITY", "ZIPCODE5", "Latitude", "Longitude", "LOCATION_CODE", "Real_Property_Asset_Name",
               "Installation_Name", "POC", "SENATOR", "REPRESENTATIVE", "outFields", "geometry=")


class Site:
    def __init__(self, doc=DOC):
        self.doc, self.calls = doc, []

    def get(self, url, hosts, max_bytes, headers=None):
        assert list(hosts) == ["services1.arcgis.com"]
        self.calls.append(url)
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        return Response(200, json.dumps(self.doc[q["returnCountOnly"][0]]).encode(), url)


def collect(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True, sleep=lambda s: None).collect(TARGET)


def loaded(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    store = EvidenceStore()
    return cat, raw, store, datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")


def changed(fn):
    doc = json.loads(json.dumps(DOC))
    fn(doc)
    return doc


def test_only_counts_are_asked_for_and_nothing_about_a_single_site(tmp_path):
    site = Site()
    cat, raw, r = collect(tmp_path, site)
    assert r["state"] == "complete" and len(site.calls) == 2
    for url in site.calls:
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        assert "/IOLP_NEW/FeatureServer/0/query" in url and q["where"] == ["1=1"]
        assert not any(word in urllib.parse.unquote(url) for word in SITE_DETAIL)
    grouped = urllib.parse.parse_qs(urllib.parse.urlsplit(site.calls[1]).query)
    assert grouped["groupByFieldsForStatistics"] == ["STATE_CD,OWNED_OR_LEASED_INDICATOR,Real_Property_Asset_type"]
    assert json.loads(grouped["outStatistics"][0])[0]["statisticType"] == "count" and grouped["returnGeometry"] == ["false"]
    src = cat.sources["gsa-buildings"]
    assert "counts by state only" in src.use_limit and "never a building, address or position" in src.use_limit
    recs = datasets.held_copy(cat, raw, ADAPTERS, TARGET)["records"]
    assert [x["count_id"] for x in recs] == ["-/L/BUILDING", "YY/F/BUILDING", "YY/F/LAND", "YY/L/BUILDING",
                                             "ZZ/F/BUILDING", "ZZ/F/STRUCTURE", "ZZ/L/BUILDING"]
    assert recs[0] == {"count_id": "-/L/BUILDING", "asset_count": 1, "owned_or_leased_indicator": "L",
                       "asset_type": "BUILDING", "record_index": 0}            # no state recorded: none made up


@pytest.mark.parametrize("doc", [
    changed(lambda d: d["true"].update(count=30)),                                           # the groups do not add up
    changed(lambda d: d["false"]["features"][0]["attributes"].update(STREET_ADDRESS="1 NEVER READ ROAD")),   # detail about an asset
    changed(lambda d: d["false"]["features"][0]["attributes"].update(Latitude=1.0)),
    changed(lambda d: d["false"]["features"][0]["attributes"].pop("ASSET_COUNT")),
    changed(lambda d: d["false"]["features"][0]["attributes"].update(ASSET_COUNT=0)),
    changed(lambda d: d["false"].update(exceededTransferLimit=True)),
    changed(lambda d: d["false"]["features"].append(d["false"]["features"][0])),            # one group twice
    changed(lambda d: d["false"]["features"][0]["attributes"].update(STATE_CD="X" * 41)),
    changed(lambda d: d["false"].pop("features")),
])
def test_an_answer_with_site_detail_or_counts_that_do_not_add_up_is_refused_whole(tmp_path, doc):
    try:
        state = collect(tmp_path, Site(doc))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"


def test_counts_are_candidates_and_nothing_about_a_site_is_held(tmp_path):
    cat, raw, store, r = loaded(tmp_path)
    assert r["records"] == 7 and r["status"] == "candidate"
    assert datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")["assertions_proposed"] == 0
    cell = store.mint_entity("property_count", "gsa-iolp", "ZZ/F/STRUCTURE")
    facts = {f.key: f.value for f in graph.facts_for(store, cell, statuses=ALL) if f.key != "source_record_sha256"}
    assert facts == {"state_code_as_reported": "ZZ", "owned_or_leased_indicator_as_reported": "F",
                     "asset_type_as_reported": "STRUCTURE", "asset_count_as_reported": 2}
    assert graph.facts_for(store, cell) == [] and graph.neighborhood(store, cell, statuses=ALL)["edges"] == []
    kinds = {row[0] for row in store.db.execute("SELECT DISTINCT kind FROM entity").fetchall()}
    assert kinds == {"property_count"}                    # no facility, organization or place entity is made
    b = modules.binding("gsa-buildings")
    assert "names no site" in b.caveat and "never ranked" in b.caveat and "not the whole federal" in b.caveat
    assert modules.owner("gsa-buildings").module_id == "gov-fac" and modules.ACTIVE.kinds["property_count"] == "gov-fac"


def test_the_sectors_questions_list_counts_and_never_rank_or_sum(tmp_path):
    _, _, store, _ = loaded(tmp_path)
    gov = modules.load_all()["gov-fac"]
    def run(aid):
        a = next(x for x in gov.analytics if x.analytic_id == aid)
        assert a.sources == ("gsa-buildings",) and "never ranked" in a.caveat and "names no site" in a.caveat
        return query.find(store, a.kind, a.where, a.follow, ALL, 50, a.count_by, sources=a.sources)
    ids = lambda out: sorted(r["entity"]["external_id"].split(":")[1] for r in out["results"])
    assert ids(run("gsa-owned-asset-counts")) == ["YY/F/BUILDING", "YY/F/LAND", "ZZ/F/BUILDING", "ZZ/F/STRUCTURE"]
    assert ids(run("gsa-leased-asset-counts")) == ["-/L/BUILDING", "YY/L/BUILDING", "ZZ/L/BUILDING"]
    by_type = {c["value"]: c["entities"] for c in run("gsa-count-groups-by-asset-type")["counts"]}
    assert by_type == {"BUILDING": 5, "LAND": 1, "STRUCTURE": 1}
    assert "not assets" in next(a for a in gov.analytics if a.analytic_id == "gsa-count-groups-by-asset-type").caveat

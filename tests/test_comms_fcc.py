"""The Communications module on the FCC's 2021 area table, with a synthetic fixture only."""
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

DOC = json.loads((Path(__file__).parent / "fixtures" / "synthetic_fcc_area.json").read_text())
ALL = graph.STATUSES
TARGET = "ds-fcc-area-table-2021"
SMALL_AREAS = ("county", "place", "cbsa", "tribal'", "'cd'")


class Site:
    def __init__(self, doc=DOC):
        self.doc, self.calls = doc, []

    def get(self, url, hosts, max_bytes, headers=None):
        assert list(hosts) == ["opendata.fcc.gov"]
        self.calls.append(url)
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        return Response(200, json.dumps(self.doc[q["$limit"][0]]).encode(), url)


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


def test_only_national_and_state_rows_of_one_table_are_asked_for(tmp_path):
    site = Site()
    cat, raw, r = collect(tmp_path, site)
    assert r["state"] == "complete" and len(site.calls) == 2
    for url in site.calls:
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        assert url.startswith("https://opendata.fcc.gov/resource/xvwq-qtaj.json?")
        assert q["$where"] == ["type in('nation','state') and tech in('acfosw','acfow')"]
        assert not any(word in q["$where"][0] for word in SMALL_AREAS)
    assert urllib.parse.parse_qs(urllib.parse.urlsplit(site.calls[0]).query)["$select"] == ["count(*) as row_count"]
    src = cat.sources["fcc-opendata"]
    assert src.status == "verified" and src.rights_status == "approved"
    assert "national and state rows only" in src.use_limit and "never a county" in src.use_limit
    recs = datasets.held_copy(cat, raw, ADAPTERS, TARGET)["records"]
    assert len(recs) == 9 and recs[0]["coverage_id"] == "2021-06/nation/0/acfosw/R/N/1000"
    blank = next(x for x in recs if x["coverage_id"] == "2021-06/state/98/acfow/R/N/25")
    assert "has_1" not in blank and blank["has_0"] == 300          # a blank stays absent
    zero = next(x for x in recs if x["coverage_id"] == "2021-06/state/98/acfosw/U/N/25")
    assert zero["has_0"] == 0                                       # a reported zero stays a zero
    assert all(x["speed"] in ("0.2", "25", "100", "1000") for x in recs)   # as text, as given


@pytest.mark.parametrize("doc", [
    changed(lambda d: d["1"][0].update(row_count="10")),                       # fewer rows than the portal counts
    changed(lambda d: d["5000"][5].update(type="county", id="98001")),         # a small area is refused, not skipped
    changed(lambda d: d["5000"][5].update(type="place")),
    changed(lambda d: d["5000"][5].update(id="980")),
    changed(lambda d: d["5000"][0].update(id="1")),
    changed(lambda d: d["5000"][0].update(tech="f")),                          # a grouping that was not asked for
    changed(lambda d: d["5000"][0].update(provider="NEVER HELD LLC")),         # a column that was not asked for
    changed(lambda d: d["5000"][0].update(has_0="about 900")),
    changed(lambda d: d["5000"][0].update(has_0="-1")),
    changed(lambda d: d["5000"][0].update(speed="fast")),
    changed(lambda d: d["5000"][0].pop("speed")),
    changed(lambda d: d["5000"].append(dict(d["5000"][0])) or d["1"][0].update(row_count="10")),   # the same group twice
    changed(lambda d: d.update({"1": {"row_count": "9"}})),
])
def test_an_answer_that_is_not_what_was_asked_for_is_refused(tmp_path, doc):
    try:
        state = collect(tmp_path, Site(doc))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"                                      # refused whole; nothing is loaded from it


def test_rows_load_as_candidate_counts_with_every_figure_as_given(tmp_path):
    cat, raw, store, r = loaded(tmp_path)
    assert r["records"] == 9 and r["status"] == "candidate"
    cell = store.mint_entity("coverage_count", "fcc-area-2021", "2021-06/nation/0/acfosw/R/N/25")
    facts = {f.key: f.value for f in graph.facts_for(store, cell, statuses=ALL)}
    assert len(facts.pop("source_record_sha256")) == 64
    assert facts == {"data_as_of_as_reported": "2021-06", "area_type_as_reported": "nation", "area_id_as_reported": "0",
                     "technology_code_as_reported": "acfosw", "urban_rural_as_reported": "R", "tribal_non_as_reported": "N",
                     "speed_as_reported": "25", "population_with_0_providers_as_reported": 900,
                     "population_with_1_provider_as_reported": 1100, "population_with_2_providers_as_reported": 5000,
                     "population_with_3_or_more_providers_as_reported": 60000}
    assert not graph.facts_for(store, cell)                         # unreviewed: hidden by default
    kinds = {row[0] for row in store.db.execute("SELECT DISTINCT kind FROM entity")}
    assert kinds == {"coverage_count"}                              # no place, provider or network is minted


def test_the_module_owns_the_source_and_its_questions_list_and_never_rank(tmp_path):
    _, _, store, _ = loaded(tmp_path)
    mod = modules.load_all()["comms"]
    assert modules.owner("fcc-opendata").module_id == "comms" and mod.ontology.kinds == {"coverage_count"}
    (binding,) = mod.datasets
    assert "overstate coverage" in binding.caveat and "absent, not zero" in binding.caveat
    fcc = [a for a in mod.analytics if a.kind == "coverage_count"]
    assert len(fcc) == 5
    for a in fcc:
        assert a.sources == ("fcc-opendata",) and "June 2021" in a.caveat and "overstate coverage" in a.caveat
        assert "nothing here says where service is weak" in a.caveat and "nothing is added up, compared or ranked" in a.caveat
    def run(aid):
        a = next(x for x in fcc if x.analytic_id == aid)
        return query.find(store, a.kind, a.where, a.follow, ALL, 50, a.count_by, sources=a.sources)
    assert run("national-coverage-all-technologies")["matched"] == 3
    assert run("national-coverage-without-satellite")["matched"] == 2
    assert run("national-coverage-at-25-mbps")["matched"] == 3
    assert {c["value"]: c["entities"] for c in run("state-coverage-rows-by-state")["counts"]} == {"98": 3, "99": 1}
    assert {c["value"]: c["entities"] for c in run("coverage-rows-by-speed")["counts"]} == {"0.2": 1, "25": 6, "100": 1, "1000": 1}

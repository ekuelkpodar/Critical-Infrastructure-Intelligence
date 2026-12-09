"""CMS Hospital General Information in the Healthcare module, with synthetic records only."""
import json
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.adapters.cms_hospitals import PROPERTIES
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_cms_hospitals.json"
ALL = graph.STATUSES
TARGET = "ds-cms-provider-data"


class Site:
    def __init__(self, doc=None):
        self.body, self.calls = FIXTURE.read_bytes() if doc is None else json.dumps(doc).encode(), []

    def get(self, url, hosts, max_bytes, headers=None):
        self.calls.append((url, list(hosts)))
        self.headers = headers
        return Response(200, self.body, url)


def collect(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True).collect(TARGET)


def loaded(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    store = EvidenceStore()
    return cat, raw, store, datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")


def test_one_request_for_one_state_and_only_the_named_columns(tmp_path):
    site = Site()
    cat, raw, r = collect(tmp_path, site)
    ((url, hosts),) = site.calls
    q = dict(parse_qsl(urlsplit(url).query))
    assert urlsplit(url).netloc == "data.cms.gov" == hosts[0] and urlsplit(url).path.endswith("/query/xubh-q36u/0")
    assert (q["conditions[0][property]"], q["conditions[0][operator]"], q["conditions[0][value]"]) == ("state", "=", "DE")
    assert [q[f"properties[{n}]"] for n in range(len(PROPERTIES))] == list(PROPERTIES) and q["limit"] == "1500"
    assert not {"address", "zip_code", "telephone_number"} & set(PROPERTIES)
    assert not [p for p in PROPERTIES if "better" in p or "worse" in p]          # an inventory, not a comparison
    assert r["state"] == "complete" and "non-commercial" in cat.sources["cms-provider-data"].use_limit
    recs = datasets.held_copy(cat, raw, ADAPTERS, TARGET)["records"]
    assert [x["facility_id"] for x in recs] == ["990001", "990002", "990003", "99000F"]
    assert all(set(x) <= {*PROPERTIES, "record_index"} for x in recs)             # columns not asked for are dropped
    assert "hospital_overall_rating" not in recs[3]                               # a blank stays absent


def test_the_request_names_the_library_and_the_collector_and_no_browser(tmp_path, monkeypatch):
    site = Site()
    collect(tmp_path, site)
    agent = site.headers["User-Agent"]
    assert agent.startswith("Python-urllib/") and agent.endswith(" cii-collector/0.1") and "Mozilla" not in agent
    monkeypatch.setattr(type(ADAPTERS["cms-provider-data"]), "user_agent", "Mozilla/5.0")
    hidden = Site()
    assert collect(tmp_path / "b", hidden)[2]["state"] != "complete" and hidden.calls == []   # a name that hides the collector is refused


@pytest.mark.parametrize("change", [
    lambda d: d.update(count=9),                                           # a partial copy that does not say so
    lambda d: d["results"].append(d["results"][0]),                        # the same hospital twice
    lambda d: d["results"][0].update(facility_id="not an id"),
    lambda d: d["results"][0].update(state="PA"),                          # not what was asked for
    lambda d: d["results"][0].pop("facility_name"),
    lambda d: d.pop("results"),
    lambda d: d.update(count=True),
])
def test_an_unexpected_response_is_refused_whole(tmp_path, change):
    doc = json.loads(FIXTURE.read_text())
    change(doc)
    if len(doc.get("results", ())) == 5:
        doc["count"] = 5
    try:
        state = collect(tmp_path, Site(doc))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"


def test_hospitals_are_candidates_with_cms_words_and_no_contact_details(tmp_path):
    cat, raw, store, r = loaded(tmp_path)
    assert r["records"] == 4 and r["status"] == "candidate"
    assert datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")["assertions_proposed"] == 0
    one = store.mint_entity("facility", "cms-ccn", "990001")
    facts = {f.key: f.value for f in graph.facts_for(store, one, statuses=ALL)}
    assert facts["cms_overall_rating_as_reported"] == "4" and facts["emergency_services_as_reported"] == "Yes"
    assert graph.neighborhood(store, one, statuses=ALL)["edges"] == []            # no link to any other id is made
    assert graph.facts_for(store, one) == []                                      # unreviewed: hidden by default
    two = {f.key: f.value for f in graph.facts_for(store, store.mint_entity("facility", "cms-ccn", "990002"), statuses=ALL)}
    assert two["cms_overall_rating_as_reported"] == "Not Available" and two["cms_overall_rating_footnote_as_reported"] == "5"
    assert "birthing_friendly_designation_as_reported" not in two
    text = " ".join(str(v) for row in store.db.execute("SELECT * FROM assertion").fetchall() for v in row)
    assert "NEVER READ" not in text and "(000)" not in text
    b = modules.binding("cms-provider-data")
    assert "is not a poor hospital" in b.caveat and "does not say which rules apply" in b.caveat
    assert modules.owner("cms-provider-data").module_id == "health"


def test_the_hospital_questions_answer_from_cms_records_only(tmp_path):
    _, _, store, _ = loaded(tmp_path)
    health = modules.load_all()["health"]
    def run(aid):
        a = next(x for x in health.analytics if x.analytic_id == aid)
        assert a.sources == ("cms-provider-data",) and "Not medical advice" in a.caveat
        return query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
    counts = lambda aid: {c["value"]: c["entities"] for c in run(aid)["counts"]}
    assert counts("hospitals-by-emergency-services") == {"Yes": 3, "No": 1}
    assert counts("hospitals-by-ownership")["Voluntary non-profit - Private"] == 2
    assert counts("hospitals-by-cms-overall-rating") == {"4": 1, "Not Available": 2, None: 1}
    assert "never a ranking" in next(x for x in health.analytics if x.analytic_id == "hospitals-by-cms-overall-rating").caveat
    assert len(counts("hospitals-by-type")) == 4

"""The Dams module on National Inventory of Dams summary counts, with a synthetic fixture only."""
import json
from pathlib import Path

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.adapters.usace_nid import BASE
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

DOC = json.loads((Path(__file__).parent / "fixtures" / "synthetic_nid_summaries.json").read_text())
ALL = graph.STATUSES
TARGET = "ds-usace-nid"
NEVER = ("991", "992", "993", "994", "995", "996", "997", "99%", "hazard", "eap", "incident", "highHazard", "latitude", "longitude", "condition")


class Site:
    def __init__(self, doc=DOC, nested=False):
        self.doc, self.calls, self.nested = doc, [], nested

    def get(self, url, hosts, max_bytes, headers=None):
        assert list(hosts) == ["nid.sec.usace.army.mil"]
        self.calls.append(url)
        body = self.doc[url.rsplit("/", 1)[1]]
        if self.nested:                       # the same summary with its breakdowns written as nested objects
            deep = {}
            for k, v in body.items():
                if "." in k:
                    deep.setdefault(k.split(".")[0], {})[k.split(".", 1)[1]] = v
                else:
                    deep[k] = v
            body = deep
        return Response(200, json.dumps(body).encode(), url)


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


@pytest.mark.parametrize("nested", [False, True])
def test_only_summaries_are_asked_for_and_hazard_and_emergency_plan_counts_are_never_read(tmp_path, nested):
    site = Site(nested=nested)
    cat, raw, r = collect(tmp_path, site)
    assert r["state"] == "complete" and site.calls == [BASE + "nation/usa", BASE + "state/DE"]
    assert all("/context-summaries/" in u and "query" not in u and "/dams/" not in u for u in site.calls)
    src = cat.sources["usace-nid"]
    assert "summary counts only" in src.use_limit and "never a single dam" in src.use_limit
    recs = datasets.held_copy(cat, raw, ADAPTERS, TARGET)["records"]
    assert len(recs) == 2 * (1 + 4 + 4 + 3 + 4)
    assert {x["group"] for x in recs} == {"total", "purpose", "owner", "type", "year"}
    assert recs[0] == {"count_id": "NATION/USA/total", "context": "NATION", "context_key": "USA", "page": 0,
                       "group": "total", "count": 40, "record_index": 0}
    text = json.dumps(recs)
    assert not any(word in text for word in NEVER)


@pytest.mark.parametrize("doc", [
    changed(lambda d: d["DE"].update(contextKey="MD")),                       # another state answered
    changed(lambda d: d["usa"].update(contextName="STATE")),
    changed(lambda d: d["DE"].pop("totalNumberOfSystems")),
    changed(lambda d: d["DE"].update({"owner.state": "3"})),                  # a count that is not a number
    changed(lambda d: d["DE"].update({"owner.state": -1})),
    changed(lambda d: [d["DE"].pop(k) for k in list(d["DE"]) if k.startswith("type.")]),      # a breakdown is gone
    changed(lambda d: d["DE"].update({"purpose.some dam name": 1})),          # a category that is not a short label
])
def test_a_summary_that_is_not_what_was_asked_for_is_refused_whole(tmp_path, doc):
    try:
        state = collect(tmp_path, Site(doc))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"


def test_counts_are_candidates_and_nothing_about_a_dam_or_its_hazard_is_held(tmp_path):
    cat, raw, store, r = loaded(tmp_path)
    assert r["records"] == 32 and r["status"] == "candidate"
    assert datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")["assertions_proposed"] == 0
    cell = store.mint_entity("dam_count", "usace-nid", "STATE/DE/purpose/hydro")
    facts = {f.key: f.value for f in graph.facts_for(store, cell, statuses=ALL) if f.key != "source_record_sha256"}
    assert facts == {"context_as_reported": "STATE", "context_key_as_reported": "DE", "breakdown": "purpose",
                     "category_as_reported": "hydro", "count_as_reported": 0}          # the source's zero is kept
    assert graph.facts_for(store, cell) == [] and graph.neighborhood(store, cell, statuses=ALL)["edges"] == []
    assert {row[0] for row in store.db.execute("SELECT DISTINCT kind FROM entity").fetchall()} == {"dam_count"}
    held = " ".join(str(v) for row in store.db.execute("SELECT predicate, object, evidence FROM assertion WHERE predicate != 'source_record_sha256'").fetchall() for v in row)
    assert not any(word in held for word in NEVER)
    b = modules.binding("usace-nid")
    assert "names no dam" in b.caveat and "never ranked" in b.caveat and "nothing about the safety" in b.caveat
    assert modules.owner("usace-nid").module_id == "dams" and modules.ACTIVE.kinds["dam_count"] == "dams"


def test_the_sectors_questions_list_counts_and_none_asks_about_hazard(tmp_path):
    _, _, store, _ = loaded(tmp_path)
    dams = modules.load_all()["dams"]
    assert len(dams.analytics) == 5
    assert not any(word in a.analytic_id + " ".join(a.where) for a in dams.analytics for word in ("hazard", "eap", "condition"))
    def run(aid):
        a = next(x for x in dams.analytics if x.analytic_id == aid)
        assert a.sources == ("usace-nid",) and "never ranked" in a.caveat and "names no dam" in a.caveat and not a.count_by
        return sorted(r["entity"]["external_id"].split(":")[1]
                      for r in query.find(store, a.kind, a.where, a.follow, ALL, 50, None, sources=a.sources)["results"])
    assert run("dam-system-totals") == ["NATION/USA/total", "STATE/DE/total"]
    assert run("dam-counts-by-owner-category") == [f"{c}/owner/{k}" for c in ("NATION/USA", "STATE/DE")
                                                   for k in ("federal", "local", "private", "state")]
    assert len(run("dam-counts-by-primary-purpose")) == 8 and len(run("dam-counts-by-dam-type")) == 6
    assert len(run("dam-counts-by-period-completed")) == 8

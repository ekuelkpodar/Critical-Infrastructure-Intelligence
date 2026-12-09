"""The Defense Industrial Base module on USAspending agency totals, with a synthetic fixture only."""
import json
from pathlib import Path

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.adapters.usaspending_agency import BASE
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

DOC = json.loads((Path(__file__).parent / "fixtures" / "synthetic_usaspending.json").read_text())
ALL = graph.STATUSES
TARGET = "ds-usaspending-awards"
NS = "usaspending"


class Site:
    def __init__(self, doc=DOC):
        self.doc, self.calls = doc, []

    def get(self, url, hosts, max_bytes, headers=None):
        self.calls.append(url)
        assert list(hosts) == ["api.usaspending.gov"]
        return Response(200, json.dumps(self.doc[url.split("?")[0].rstrip("/").split("/")[-1]]).encode(), url)


def collect(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True).collect(TARGET)


def loaded(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    store = EvidenceStore()
    return cat, raw, store, datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")


def changed(path, value):
    doc = json.loads(json.dumps(DOC))
    node = doc
    for k in path[:-1]:
        node = node[k]
    if value is None:
        del node[path[-1]]
    else:
        node[path[-1]] = value
    return doc


def test_three_requests_for_totals_and_never_for_an_award_or_a_recipient(tmp_path):
    site = Site()
    cat, raw, r = collect(tmp_path, site)
    assert r["state"] == "complete" and site.calls == [
        BASE + "awards/?fiscal_year=2025", BASE + "obligations_by_award_category/?fiscal_year=2025",
        BASE + "sub_agency/?fiscal_year=2025&limit=100&page=1"]
    assert all("/agency/097/" in u and "recipient" not in u and "search" not in u for u in site.calls)
    src = cat.sources["usaspending"]
    assert "category totals only" in src.use_limit and "never a named recipient" in src.use_limit
    recs = datasets.held_copy(cat, raw, ADAPTERS, TARGET)["records"]
    assert [x["grouping"] for x in recs] == ["agency"] + ["award_category"] * 6 + ["sub_agency"] * 3
    assert [x["name"] for x in recs[7:]] == sorted(x["name"] for x in recs[7:])        # by name, not by amount
    assert recs[1] == {"total_id": "2025/097/award-category/contracts", "grouping": "award_category", "fiscal_year": 2025,
                       "toptier_code": "097", "category": "contracts", "aggregated_amount": 900.25, "record_index": 1}
    assert "NEVER READ" not in str(recs) and "children" not in str(recs)               # contracting offices are dropped
    assert "abbreviation" not in recs[7]                                               # a blank is not a value


@pytest.mark.parametrize("doc", [
    changed(("awards", "toptier_code"), "012"),                                        # another agency answered
    changed(("sub_agency", "fiscal_year"), 2024),                                      # another year answered
    changed(("awards", "obligations"), None),
    changed(("awards", "transaction_count"), "1234"),
    changed(("obligations_by_award_category", "total_aggregated_amount"), 999.0),      # the rows do not add up
    changed(("obligations_by_award_category", "results", 0, "aggregated_amount"), None),
    changed(("obligations_by_award_category", "results"), []),
    changed(("sub_agency", "page_metadata", "hasNext"), True),                         # more pages than were read
    changed(("sub_agency", "page_metadata", "total"), 4),
    changed(("sub_agency", "results", 1, "name"), "Imaginary Department of Synthetics (test data)"),   # a name twice
    changed(("sub_agency", "results", 2, "total_obligations"), None),
])
def test_an_answer_that_is_not_what_was_asked_for_is_refused_whole(tmp_path, doc):
    try:
        state = collect(tmp_path, Site(doc))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"


def test_totals_are_candidates_owned_by_the_engine_and_a_reported_zero_is_kept(tmp_path):
    cat, raw, store, r = loaded(tmp_path)
    assert r["records"] == 10 and r["status"] == "candidate"
    assert datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")["assertions_proposed"] == 0
    def facts(ident):
        ent = store.mint_entity("spending_total", NS, ident)
        assert graph.facts_for(store, ent) == [] and graph.neighborhood(store, ent, statuses=ALL)["edges"] == []
        return {f.key: f.value for f in graph.facts_for(store, ent, statuses=ALL) if f.key != "source_record_sha256"}
    assert facts("2025/097/agency") == {
        "grouping": "agency", "fiscal_year": 2025, "agency_toptier_code_as_reported": "097",
        "obligated_amount_as_reported": 1000.5, "transaction_count_as_reported": 1234,
        "latest_action_date_as_reported": "2025-09-30T00:00:00"}
    assert facts("2025/097/award-category/idvs")["obligated_amount_as_reported"] == 0.0     # the source's zero, not a blank
    sub = facts("2025/097/sub-agency/Example Field Activity (test data)")
    assert sub["new_award_count_as_reported"] == 0 and "sub_agency_abbreviation_as_reported" not in sub
    kinds = {row[0] for row in store.db.execute("SELECT DISTINCT kind FROM entity").fetchall()}
    assert kinds == {"spending_total"}                    # a sub-agency is a name on a total, not an organization
    text = " ".join(str(v) for row in store.db.execute("SELECT * FROM assertion").fetchall() for v in row)
    assert "NEVER READ" not in text and "ZZ0001" not in text
    b = modules.binding("usaspending")
    assert "names no" in b.caveat and "never ranked" in b.caveat and "not a payment" in b.caveat
    assert modules.owner("usaspending").module_id == "economic" and modules.ACTIVE.kinds["spending_total"] == "economic"


def test_the_sector_binds_nothing_and_its_questions_describe_the_buyer_only(tmp_path):
    _, _, store, _ = loaded(tmp_path)
    dib = modules.load_all()["dib"]
    assert dib.kind == "sector" and dib.consumes == ("usaspending",) and not dib.datasets and not dib.ontology.kinds
    assert modules.check(load_catalog()) == []
    with pytest.raises(ValueError):
        dib.schemas["award_category_reading"](category="contracts", read_as="the size of the sector")
    def run(aid):
        a = next(x for x in dib.analytics if x.analytic_id == aid)
        assert a.sources == ("usaspending",) and not a.count_by
        assert "never ranked" in a.caveat and "no recipient" in a.caveat and "nothing about any contractor" in a.caveat
        return [r["entity"]["external_id"] for r in query.find(store, a.kind, a.where, a.follow, ALL, 50, None, sources=a.sources)["results"]]
    assert len(dib.analytics) == 10
    assert run("defense-agency-total") == ["usaspending:2025/097/agency"]
    assert len(run("defense-obligations-by-award-category")) == 6
    assert run("defense-contracts-obligations") == ["usaspending:2025/097/award-category/contracts"]
    assert run("defense-idvs-obligations") == ["usaspending:2025/097/award-category/idvs"]
    assert len(run("defense-obligations-by-sub-agency")) == 3
    assert "module's own" in next(a for a in dib.analytics if a.analytic_id == "defense-contracts-obligations").caveat


# -- contract totals by industry code: asked with a request body -----------------------------
from cii.adapters.usaspending_agency import NAICS_PAGES, NAICS_URL  # noqa: E402

PAGES = json.loads((Path(__file__).parent / "fixtures" / "synthetic_usaspending_naics.json").read_text())
INDUSTRY = "ds-usaspending-naics"


class Asked:
    def __init__(self, pages=PAGES):
        self.pages, self.bodies = pages, []

    def get(self, url, hosts, max_bytes, headers=None):
        raise AssertionError("industry totals are asked with a body")

    def post(self, url, hosts, max_bytes, body, headers=None):
        assert url == NAICS_URL and list(hosts) == ["api.usaspending.gov"]
        self.bodies.append(json.loads(body))
        return Response(200, json.dumps(self.pages[str(self.bodies[-1]["page"])]).encode(), url)


def industries(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True).collect(INDUSTRY)


def test_industry_totals_ask_for_codes_and_amounts_and_nothing_that_names_anyone(tmp_path):
    site = Asked()
    cat, raw, r = industries(tmp_path, site)
    assert r["state"] == "complete" and [b["page"] for b in site.bodies] == list(range(1, NAICS_PAGES + 1))
    for b in site.bodies:
        assert b["category"] == "naics" and b["limit"] == 100 and set(b) == {"filters", "category", "limit", "page"}
        assert set(b["filters"]) == {"time_period", "agencies", "award_type_codes"}       # no recipient, no place, no keyword
        assert b["filters"]["award_type_codes"] == ["A", "B", "C", "D"]
    recs = datasets.held_copy(cat, raw, ADAPTERS, INDUSTRY)["records"]
    assert len(recs) == 100 and [x["total_id"] for x in recs] == sorted(x["total_id"] for x in recs)   # by code, not amount
    by = {x["total_id"].split("/")[-1]: x for x in recs}
    assert by["339999"]["amount"] == 5000.5 and by["519999"]["amount"] == -2.5 and by["311999"]["page"] == 2
    assert "no-code-given" not in by and all(x["code"] for x in recs)                 # an amount with no code is not loaded
    assert all(set(x) <= {"total_id", "grouping", "fiscal_year", "scope", "amount", "page", "code", "name", "record_index"} for x in recs)


def _pages(**changes):
    doc = json.loads(json.dumps(PAGES))
    for path, value in changes.items():
        node, keys = doc, path.split("__")
        for k in keys[:-1]:
            node = node[int(k)] if isinstance(node, list) else node[k]
        node[int(keys[-1]) if isinstance(node, list) else keys[-1]] = value
    return doc


@pytest.mark.parametrize("pages", [
    _pages(**{f"{NAICS_PAGES}__page_metadata__hasNext": True, "2__page_metadata__hasNext": True, "2__results": PAGES["1"]["results"][5:] + PAGES["1"]["results"][:5]}),
    _pages(**{"2__category": "recipient"}),                                   # another grouping answered
    _pages(**{"1__spending_level": "awards"}),
    _pages(**{"2__page_metadata__page": 3}),
    _pages(**{"3__results": [{"code": "111111", "name": "x", "amount": 1.0}]}),            # rows after "no more"
    _pages(**{"1__results__0__amount": None}),
    _pages(**{"1__results__0__code": "33-99"}),
    _pages(**{"2__results__0__code": "339999"}),                              # one code twice
    _pages(**{"1__results": PAGES["1"]["results"][:50]}),                     # short page that says more follow
])
def test_an_industry_answer_that_is_incomplete_or_not_what_was_asked_is_refused(tmp_path, pages):
    try:
        state = industries(tmp_path, Asked(pages))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"


def test_industry_totals_load_as_candidates_and_the_sector_lists_them_by_code_prefix(tmp_path):
    cat, raw, _ = industries(tmp_path, Asked())
    store = EvidenceStore()
    r = datasets.load(store, cat, raw, ADAPTERS, INDUSTRY, created_by="test-loader")
    assert r["records"] == 100 and r["status"] == "candidate"
    ent = store.mint_entity("spending_total", NS, "2025/097/naics/519999")
    facts = {f.key: f.value for f in graph.facts_for(store, ent, statuses=ALL) if f.key != "source_record_sha256"}
    assert facts == {"grouping": "naics", "fiscal_year": 2025, "obligated_amount_as_reported": -2.5,
                     "naics_code_as_reported": "519999", "naics_title_as_reported": "Example Information Services (test data)",
                     "request_scope": facts["request_scope"]} and "all places" in facts["request_scope"]
    assert graph.facts_for(store, ent) == []
    b = modules.binding("usaspending", "industry-obligation-totals")
    assert b is not modules.binding("usaspending") and "who" in b.caveat and "never ranked" in b.caveat
    dib = modules.load_all()["dib"]
    def run(aid):
        a = next(x for x in dib.analytics if x.analytic_id == aid)
        assert "never ranked" in a.caveat and "no recipient" in a.caveat and "module's own" in a.caveat and not a.count_by
        return {r["entity"]["external_id"].split("/")[-1]
                for r in query.find(store, a.kind, a.where, a.follow, ALL, 500, None, sources=a.sources)["results"]}
    assert len(run("defense-contract-totals-by-industry")) == 100
    assert run("defense-contract-totals-manufacturing") == {"339999", "311999"}
    assert run("defense-contract-totals-professional-and-technical-services") == {"541999"}
    assert run("defense-contract-totals-construction") == {"236999"}
    assert run("defense-contract-totals-information") == {"519999"}

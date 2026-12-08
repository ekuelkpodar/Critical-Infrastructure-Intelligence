"""The Financial Services module on FDIC BankFind, with synthetic records only."""
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.adapters.fdic import FIELDS
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_fdic.json"
ALL = graph.STATUSES


class Site:
    def __init__(self, doc=None):
        self.body, self.calls = FIXTURE.read_bytes() if doc is None else json.dumps(doc).encode(), []

    def get(self, url, hosts, max_bytes, headers=None):
        self.calls.append((url, list(hosts)))
        return Response(200, self.body, url)


def collect(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True).collect("ds-fdic-institutions")


def loaded(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    store = EvidenceStore()
    return cat, raw, store, datasets.load(store, cat, raw, ADAPTERS, "ds-fdic-institutions", created_by="test-loader")


def test_one_request_for_one_state_and_only_the_named_fields(tmp_path):
    site = Site()
    cat, raw, r = collect(tmp_path, site)
    ((url, hosts),) = site.calls
    q = parse_qs(urlsplit(url).query)
    assert urlsplit(url).netloc == "api.fdic.gov" == hosts[0] and q["filters"] == ["STALP:DE"] and q["limit"] == ["10000"]
    assert q["fields"][0].split(",") == list(FIELDS) and not {"ADDRESS", "WEBADDR", "ZIP"} & set(FIELDS)
    assert "api_key" not in q and r["state"] == "complete"
    src = cat.sources["fdic-bankfind"]
    assert "non-commercial" in src.use_limit and "no reuse statement" in src.use_limit
    recs = datasets.held_copy(cat, raw, ADAPTERS, "ds-fdic-institutions")["records"]
    assert [x["CERT"] for x in recs] == ["990001", "990002", "990003", "990004"]
    assert "ASSET" not in recs[2] and all(set(x) <= {*FIELDS, "record_index"} for x in recs)   # null stays absent; nothing unrequested kept


@pytest.mark.parametrize("change", [
    lambda d: d["meta"].update(total=5),                                   # a partial copy that does not say so
    lambda d: d["data"].append(d["data"][0]),                              # the same certificate twice
    lambda d: d["data"][0]["data"].update(CERT="not-a-number"),
    lambda d: d["data"][0]["data"].update(STALP="PA"),                     # not what was asked for
    lambda d: d["data"][0]["data"].pop("NAME"),
    lambda d: d.pop("meta"),
])
def test_an_unexpected_response_is_refused_whole(tmp_path, change):
    doc = json.loads(FIXTURE.read_text())
    change(doc)
    if "meta" in doc and len(doc["data"]) == 5:
        doc["meta"]["total"] = 5
    try:
        state = collect(tmp_path, Site(doc))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"


def test_amounts_keep_their_report_date_and_nothing_is_a_rating(tmp_path):
    cat, raw, store, r = loaded(tmp_path)
    assert r["records"] == 4 and r["status"] == "candidate"
    assert datasets.load(store, cat, raw, ADAPTERS, "ds-fdic-institutions", created_by="test-loader")["assertions_proposed"] == 0
    bank = store.mint_entity("organization", "fdic-cert", "990001")
    facts = {f.key: f.value for f in graph.facts_for(store, bank, statuses=ALL)}
    assert facts["total_assets_thousand_usd_as_reported"] == {"value": 25000000, "report_date": "09/30/1999"}
    assert facts["primary_federal_regulator_code_as_reported"] == "OCC" and facts["established_date_as_reported"] == "01/01/1901"
    (edge,) = graph.neighborhood(store, bank, statuses=ALL)["edges"]
    assert edge["predicate"] == "HELD_BY" and edge["object"] == store.mint_entity("organization", "fed-rssd", "9900100")
    independent = store.mint_entity("organization", "fdic-cert", "990002")
    assert graph.neighborhood(store, independent, statuses=ALL)["edges"] == []       # RSSDHCR 0: no holder is invented
    silent = {f.key for f in graph.facts_for(store, store.mint_entity("organization", "fdic-cert", "990003"), statuses=ALL)}
    assert "total_assets_thousand_usd_as_reported" not in silent
    text = " ".join(str(v) for row in store.db.execute("SELECT * FROM assertion").fetchall() for v in row)
    assert "NEVER READ" not in text and "example.invalid" not in text
    b = modules.binding("fdic-bankfind")
    assert "not investment advice" in b.caveat and "does not say which rules apply" in b.caveat
    assert modules.ACTIVE.predicate_owner["HELD_BY"] == "fin" and modules.owner("fdic-bankfind").module_id == "fin"


def test_the_sectors_questions_answer_from_fdic_records_only(tmp_path):
    _, _, store, _ = loaded(tmp_path)
    fin = modules.load_all()["fin"]
    def run(aid):
        a = next(x for x in fin.analytics if x.analytic_id == aid)
        assert "not investment advice" in a.caveat
        return query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
    assert {c["value"]: c["entities"] for c in run("institutions-by-class")["counts"]} == {"N": 1, "NM": 1, "SM": 1, "SB": 1}
    assert {c["value"]: c["entities"] for c in run("institutions-by-primary-regulator")["counts"]} == {"FDIC": 2, "FED": 1, "OCC": 1}
    holders = run("active-institutions-by-top-holder")
    assert holders["matched"] == 3 and [(c["label"], c["entities"]) for c in holders["counts"]] == [("SYNTHETIC HOLDINGS", 2)]
    big = run("active-institutions-reporting-10bn-assets-or-more")
    assert [r["entity"]["external_id"] for r in big["results"]] == ["fdic-cert:990001"]
    spec = run("active-institutions-by-specialization")["counts"]
    assert spec[-1] == {"value": None, "entities": 1, "meaning": "nothing recorded; not the same as none"}

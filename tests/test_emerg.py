"""The Emergency Services module on OpenFEMA disaster declarations, with synthetic records only."""
import copy
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.adapters.openfema import SELECT
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "synthetic_openfema.json").read_text())
ALL = graph.STATUSES
TARGET = "ds-openfema-declarations"


class Site:
    def __init__(self, doc=None):
        self.doc, self.calls = FIXTURE if doc is None else doc, []

    def get(self, url, hosts, max_bytes, headers=None):
        self.calls.append((url, list(hosts)))
        return Response(200, json.dumps(self.doc).encode(), url)


def collect(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True).collect(TARGET)


def loaded(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    store = EvidenceStore()
    return cat, raw, store, datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")


def test_one_request_for_one_state_with_the_count_and_named_fields(tmp_path):
    site = Site()
    cat, raw, r = collect(tmp_path, site)
    ((url, hosts),) = site.calls
    q = parse_qs(urlsplit(url).query)
    assert urlsplit(url).netloc == "www.fema.gov" == hosts[0] and urlsplit(url).path.endswith("/v2/DisasterDeclarationsSummaries")
    assert q["$filter"] == ["state eq 'DE'"] and q["$count"] == ["true"] and q["$top"] == ["10000"]
    assert q["$select"][0].split(",") == list(SELECT) and not {"hash", "id", "lastIAFilingDate"} & set(SELECT)
    assert r["state"] == "complete"
    src = cat.sources["fema"]
    assert "statistical research" in src.use_limit and "not endorsed by FEMA" in src.notice
    assert cat.sources["fema-nri"].status == "candidate"                      # the other FEMA product is not covered
    recs = datasets.held_copy(cat, raw, ADAPTERS, TARGET)["records"]
    # Four rows in the source, three declarations here: the two-county one is one record with two areas.
    assert [x["femaDeclarationString"] for x in recs] == ["DR-9901-DE", "EM-9902-DE", "DR-9903-DE"]
    assert [a["designatedArea"] for a in recs[0]["designatedAreas"]] == ["Synthetic A (County)", "Synthetic B (County)"]
    assert "incidentEndDate" not in recs[0] and recs[2]["paProgramDeclared"] is False and "hash" not in recs[0]


def change(fn):
    def apply():
        doc = copy.deepcopy(FIXTURE)
        fn(doc)
        return doc
    return apply


ROWS = "DisasterDeclarationsSummaries"


@pytest.mark.parametrize("make", [
    change(lambda d: d["metadata"].update(count=9)),                           # a page cut short
    change(lambda d: d["metadata"].pop("count")),
    change(lambda d: d[ROWS][0].update(state="PA")),
    change(lambda d: d[ROWS][0].update(femaDeclarationString="nine-nine")),
    change(lambda d: d[ROWS][1].update(incidentType="Fire")),                  # two rows of one declaration disagree
    change(lambda d: d[ROWS][1].update(placeCode="99001", fipsCountyCode="001", designatedArea="Synthetic A (County)")),
    change(lambda d: d[ROWS][0].update(designatedArea="")),
    change(lambda d: d.pop(ROWS)),
])
def test_an_unexpected_response_is_refused_whole(tmp_path, make):
    try:
        state = collect(tmp_path, Site(make()))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"


def test_declarations_are_candidates_and_false_is_kept_while_blank_is_not(tmp_path):
    cat, raw, store, r = loaded(tmp_path)
    assert r["records"] == 3 and r["status"] == "candidate"
    assert datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")["assertions_proposed"] == 0
    decl = lambda i: store.mint_entity("disaster_declaration", "fema-declaration", i)
    facts = lambda i: {f.key: f.value for f in graph.facts_for(store, decl(i), statuses=ALL)}
    one, three = facts("DR-9901-DE"), facts("DR-9903-DE")
    assert [a["designatedArea"] for a in one["designated_areas_as_reported"]] == ["Synthetic A (County)", "Synthetic B (County)"]
    assert one["public_assistance_program_declared_as_reported"] is True and "incident_end_date_as_reported" not in one
    assert three["public_assistance_program_declared_as_reported"] is False
    assert graph.facts_for(store, decl("DR-9901-DE")) == [] and graph.neighborhood(store, decl("DR-9901-DE"), statuses=ALL)["edges"] == []
    text = " ".join(str(v) for row in store.db.execute("SELECT * FROM assertion").fetchall() for v in row)
    assert "NEVER READ" not in text
    b = modules.binding("fema", "disaster-declarations")
    assert "not a measure of harm" in b.caveat and "identify" in b.caveat
    assert modules.owner("fema").module_id == "emerg" and modules.ACTIVE.kinds["disaster_declaration"] == "emerg"


def test_the_sectors_questions_answer_from_fema_records_only(tmp_path):
    _, _, store, _ = loaded(tmp_path)
    emerg = modules.load_all()["emerg"]
    def run(aid):
        a = next(x for x in emerg.analytics if x.analytic_id == aid)
        assert a.sources == ("fema",) and "not a measure of harm" in a.caveat
        return query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
    counts = lambda aid: {c["value"]: c["entities"] for c in run(aid)["counts"]}
    assert counts("declarations-by-incident-type") == {"Flood": 1, "Hurricane": 1, "Severe Storm": 1}
    assert counts("declarations-by-declaration-type") == {"DR": 2, "EM": 1}
    assert counts("declarations-by-fiscal-year") == {"1999": 2, "2000": 1}
    ids = lambda aid: sorted(r["entity"]["external_id"] for r in run(aid)["results"])
    assert ids("declarations-with-public-assistance") == ["fema-declaration:DR-9901-DE", "fema-declaration:EM-9902-DE"]
    assert ids("major-disaster-declarations") == ["fema-declaration:DR-9901-DE", "fema-declaration:DR-9903-DE"]

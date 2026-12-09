"""The Water module on EPA's SDWIS inventory, with synthetic records only."""
import csv
import io
import zipfile
from pathlib import Path

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.adapters.epa_sdwis import COLUMNS, KEYS, NEVER_READ, URL
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_sdwis.zip"
ALL = graph.STATUSES


class Site:
    def __init__(self, body=None):
        self.body, self.calls = FIXTURE.read_bytes() if body is None else body, []

    def get(self, url, hosts, max_bytes, headers=None):
        self.calls.append(url)
        return Response(200, self.body, url)


def table(rows, head):
    b = io.StringIO()
    w = csv.writer(b)
    w.writerow(head)
    w.writerows(rows)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("SDWA_PUB_WATER_SYSTEMS.csv", b.getvalue())
    return out.getvalue()


HEAD = [*KEYS, *COLUMNS, "ADMIN_NAME"]
ROW = ["1999Q4", "DE9990001", "SYNTHETIC", "DE", "03", "A", "CWS", "L", "10", "GW", "GW", "5", "N", "N", "State", "A PERSON"]


def collect(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True).collect("ds-epa-sdwis-systems")


def test_one_bulk_request_to_the_confirmed_host_and_only_the_newest_quarter_of_the_pilot(tmp_path):
    site = Site()
    cat, raw, r = collect(tmp_path, site)
    src = cat.sources["epa-sdwis"]
    assert site.calls == [URL] and list(src.hosts) == ["echo.epa.gov"] and "non-commercial" in src.use_limit
    assert r["state"] == "complete" and r["requests_made"] == 1
    recs = datasets.held_copy(cat, raw, ADAPTERS, "ds-epa-sdwis-systems")["records"]
    assert [x["PWSID"] for x in recs] == ["DE9990001", "DE9990002", "DE9990003", "DE9990004"]   # no PA system, no 1999Q3-only system
    assert recs[0]["POPULATION_SERVED_COUNT"] == "25000" and {x["SUBMISSIONYEARQUARTER"] for x in recs} == {"1999Q4"}
    assert "POPULATION_SERVED_COUNT" not in recs[2]                    # blank stays absent


def test_a_persons_name_and_contact_details_never_reach_a_record_or_the_store(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    recs = datasets.held_copy(cat, raw, ADAPTERS, "ds-epa-sdwis-systems")["records"]
    allowed = {*KEYS, *COLUMNS, "record_index"}
    assert all(set(x) <= allowed for x in recs) and not set(NEVER_READ) & allowed
    store = EvidenceStore()
    datasets.load(store, cat, raw, ADAPTERS, "ds-epa-sdwis-systems", created_by="test-loader")
    everything = " ".join(" ".join(str(v) for v in row) for row in store.db.execute("SELECT * FROM assertion").fetchall())
    everything += " ".join(str(v) for row in store.db.execute("SELECT * FROM entity").fetchall() for v in row)
    for private in ("SYNTHETIC PERSON", "example.invalid", "(000) 000-0000", "NOWHERE RD", "SYNTHETIC ORG", "NEVER-READ"):
        assert private not in everything


@pytest.mark.parametrize("broken", [
    b"not a zip",
    table([ROW], [c if c != "PWS_TYPE_CODE" else "TYPE" for c in HEAD]),      # a documented column is missing
    table([ROW, ROW], HEAD),                                                   # the same system twice in one quarter
    table([["1999-4"] + ROW[1:]], HEAD),                                       # a quarter in another format
    table([ROW[:1] + ["bad id"] + ROW[2:]], HEAD),
])
def test_an_unexpected_file_is_refused_whole(tmp_path, broken):
    with pytest.raises(Exception):
        r = collect(tmp_path, Site(broken))[2]
        assert r["state"] != "complete", r
        raise ValueError(r["reason"])


def test_the_inventory_loads_as_reported_facts_and_asserts_nothing_about_compliance(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    store = EvidenceStore()
    r = datasets.load(store, cat, raw, ADAPTERS, "ds-epa-sdwis-systems", created_by="test-loader")
    assert r["records"] == 4 and r["status"] == "candidate"
    assert datasets.load(store, cat, raw, ADAPTERS, "ds-epa-sdwis-systems", created_by="test-loader")["assertions_proposed"] == 0
    town = store.mint_entity("water_system", "epa-pwsid", "DE9990001")
    facts = {f.key: f.value for f in graph.facts_for(store, town, statuses=ALL)}
    assert facts["population_served_as_reported"] == "25000" and facts["pws_type_code_as_reported"] == "CWS"
    assert facts["sdwis_snapshot_quarter"] == "1999Q4" and facts["primacy_agency_code_as_reported"] == "DE"
    assert graph.neighborhood(store, town, statuses=ALL)["edges"] == []          # no location, violation or supplier is asserted
    kinds = {r["predicate"] for r in store.db.execute("SELECT DISTINCT predicate FROM assertion")}
    assert not any("violat" in k.lower() or "contact" in k.lower() for k in kinds)
    b = modules.binding("epa-sdwis")
    assert "inventory" in b.caveat and "never read" in b.caveat and modules.owner("epa-sdwis").module_id == "water"
    assert modules.ACTIVE.kinds["water_system"] == "water"


def test_the_sectors_questions_answer_from_the_inventory(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    store = EvidenceStore()
    datasets.load(store, cat, raw, ADAPTERS, "ds-epa-sdwis-systems", created_by="test-loader")
    water = modules.load_all()["water"]
    def run(aid):
        a = next(x for x in water.analytics if x.analytic_id == aid)
        return query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
    assert {c["value"]: c["entities"] for c in run("systems-by-type")["counts"]} == {"CWS": 2, "NTNCWS": 1, "TNCWS": 1}
    by_source = run("systems-by-primary-source")["counts"]
    assert {"value": "GW", "entities": 2} in by_source and by_source[-1]["value"] is None and by_source[-1]["entities"] == 1
    assert [r["entity"]["external_id"] for r in run("community-systems-serving-10000-or-more")["results"]] == ["epa-pwsid:DE9990001"]
    assert run("active-community-systems")["matched"] == 2

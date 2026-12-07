"""EPA FRS bulk-file adapter and the chemical module's binding. Every record is synthetic."""
import csv
import io
import zipfile

import pytest

from cii import datasets, graph
from cii.adapters import ADAPTERS
from cii.adapters.epa_frs import URL
from cii.catalog import load_catalog
from cii.collect import Collector, Refused, Response, check_url
from cii.raw import RawStore
from cii.store import EvidenceStore

FAC_HEAD = ["FAC_NAME", "FAC_STREET", "FAC_CITY", "FAC_STATE", "FAC_ZIP", "REGISTRY_ID", "FAC_COUNTY",
            "FAC_EPA_REGION", "LATITUDE_MEASURE", "LONGITUDE_MEASURE"]
LINK_HEAD = ["PGM_SYS_ACRNM", "PGM_SYS_ID", "REGISTRY_ID", "PRIMARY_NAME", "LOCATION_ADDRESS",
             "SUPPLEMENTAL_LOCATION", "CITY_NAME", "COUNTY_NAME", "FIPS_CODE", "STATE_CODE", "STATE_NAME",
             "COUNTRY_NAME", "POSTAL_CODE"]
FACS = [
    ["SYNTHETIC WORKS B", "2 TEST RD", "", "DE", "00002", "990000000002", "", "03", "", ""],
    ["SYNTHETIC WORKS A", "1 TEST RD", "TESTVILLE", "DE", "00001", "990000000001", "TEST", "03", "39.1", "-75.5"],
    ["NOT IN TRI", "3 TEST RD", "TESTVILLE", "DE", "00003", "990000000003", "TEST", "03", "39.2", "-75.6"],
    ["OTHER STATE", "4 TEST RD", "ELSEWHERE", "ZZ", "00004", "990000000004", "TEST", "09", "1", "2"],
]
LINKS = [
    ["TRIS", "00000DETST1", "990000000001", "SYNTHETIC WORKS A (TRI)"] + [""] * 9,
    ["RCRAINFO", "DET000000001", "990000000001", "SYNTHETIC WORKS A"] + [""] * 9,
    ["TRIS", "00000DETST1", "990000000001", "SYNTHETIC WORKS A (TRI)"] + [""] * 9,      # the same link twice
    ["TRIS", "00000DETST2", "990000000002", ""] + [""] * 9,
    ["AIR", "DE0000000003", "990000000003", "NOT IN TRI"] + [""] * 9,
    ["TRIS", "00000ZZTST4", "990000000004", "OTHER STATE"] + [""] * 9,
]


CODE_HEAD = ["PGM_SYS_ID", "PGM_SYS_ACNRM", "{}_CODE", "REGISTRY_ID"]     # spelled as the real file spells it
NAICS = [
    ["00000DETST1", "TRIS", "999991", "990000000001"],
    ["DET000000001", "RCRAINFO", "999992", "990000000001"],
    ["00000DETST1", "TRIS", "999991", "990000000001"],            # the same listing twice
    ["DE0000000003", "AIR", "999993", "990000000003"],            # outside the pilot scope
]
SIC = [["00000DETST1", "TRIS", "9991", "990000000001"]]


def _csv(head, rows) -> str:
    out = io.StringIO()
    w = csv.writer(out, quoting=csv.QUOTE_ALL)
    w.writerow(head)
    w.writerows(rows)
    return out.getvalue()


def archive(facs=FACS, links=LINKS, fac_head=FAC_HEAD, names=("FRS_FACILITIES.csv", "FRS_PROGRAM_LINKS.csv"),
            naics=NAICS, codes=True, code_head=CODE_HEAD) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(names[0], _csv(fac_head, facs))
        z.writestr(names[1], _csv(LINK_HEAD, links))
        if codes:
            z.writestr("FRS_NAICS_CODES.csv", _csv([c.format("NAICS") for c in code_head], naics))
            z.writestr("FRS_SIC_CODES.csv", _csv([c.format("SIC") for c in code_head], SIC))
    return out.getvalue()


class Echo:
    def __init__(self, body=None):
        self.body, self.calls, self.caps = archive() if body is None else body, [], []

    def get(self, url, hosts, max_bytes, headers=None):
        check_url(url, hosts)
        self.calls.append(url)
        self.caps.append(max_bytes)
        return Response(200, self.body, url)


def collect(tmp_path, transport, **kw):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, transport, ADAPTERS, live=True, **kw).collect("ds-epa-frs-facilities")


def test_one_request_for_the_bulk_file_with_its_own_size_cap_and_only_that_host_allowed(tmp_path):
    site = Echo()
    cat, raw, r = collect(tmp_path, site)
    assert r["state"] == "complete" and r["requests_made"] == 1 and site.calls == [URL]
    assert site.caps == [ADAPTERS["epa-frs"].max_bytes] and site.caps[0] > 5_000_000
    src = cat.sources["epa-frs"]
    assert list(src.hosts) == ["echo.epa.gov"] and "non-commercial" in src.use_limit
    with pytest.raises(Refused):                                   # the web service that never answered is gone
        check_url("https://frs-public.epa.gov/ords/frs_public2/x", src.hosts)


def test_records_are_the_pilot_scope_only_with_absent_values_left_absent(tmp_path):
    _, _, r = collect(tmp_path, Echo())
    a, b = r["records"]                                            # sorted by registry id, so stable
    assert (a["RegistryId"], b["RegistryId"]) == ("990000000001", "990000000002")
    assert [p["ProgramSystemAcronym"] for p in a["programs"]] == ["RCRAINFO", "TRIS"]      # the repeat is dropped
    assert b["programs"] == [{"ProgramSystemAcronym": "TRIS", "ProgramSystemId": "00000DETST2"}]
    assert "CityName" not in b and "Latitude" not in b and "FAC_EPA_REGION" not in a
    assert a["naics"] == [{"code": "999991", "program": "TRIS", "id": "00000DETST1"},
                          {"code": "999992", "program": "RCRAINFO", "id": "DET000000001"}]
    assert a["sic"] == [{"code": "9991", "program": "TRIS", "id": "00000DETST1"}] and b["naics"] == b["sic"] == []


@pytest.mark.parametrize("broken", [
    b"<html>moved</html>",                                                        # not an archive
    archive(names=("OTHER.csv", "FRS_PROGRAM_LINKS.csv")),                        # a member is missing
    archive(fac_head=["NAME"] + FAC_HEAD[1:]),                                    # a column was renamed
    archive(facs=[["X", "", "", "DE", "", "abc", "", "", "", ""]]),               # not a registry id
    archive(facs=[FACS[1], FACS[1]]),                                             # repeated id
    archive(codes=False),                                                         # the industry-code files are missing
    archive(code_head=["PGM_SYS_ID", "PROGRAM", "{}_CODE", "REGISTRY_ID"]),       # no program acronym column
])
def test_an_unexpected_file_is_refused_whole(tmp_path, broken):
    with pytest.raises(ValueError):
        collect(tmp_path, Echo(broken))


def test_the_large_file_is_not_asked_for_again_within_days_unless_told_to(tmp_path):
    cat, raw, site = load_catalog(), RawStore(tmp_path), Echo()
    clock = {"now": "2026-12-07T00:00:00+00:00"}
    def run(**kw):
        return Collector(cat, raw, site, ADAPTERS, live=True, clock=lambda: clock["now"], **kw).collect(
            "ds-epa-frs-facilities")
    run()
    clock["now"] = "2026-12-09T00:00:00+00:00"                     # two days on: past the usual hour
    assert run()["requests_made"] == 0 and len(site.calls) == 1
    assert run(min_refresh_seconds=0)["requests_made"] == 1        # "ask now" still means ask now
    clock["now"] = "2026-12-20T00:00:00+00:00"
    assert run()["requests_made"] == 1


def test_records_read_from_a_held_copy_are_kept_and_the_archive_is_not_read_twice(tmp_path, monkeypatch):
    cat, raw, r = collect(tmp_path, Echo())
    monkeypatch.setattr(type(ADAPTERS["epa-frs"]), "_read", staticmethod(lambda body: 1 / 0))
    held = datasets.held_copy(cat, raw, ADAPTERS, "ds-epa-frs-facilities")
    assert held["records"] == r["records"]


def test_facilities_load_as_identity_only_candidates(tmp_path):
    cat, raw, _ = collect(tmp_path, Echo())
    store = EvidenceStore()
    r = datasets.load(store, cat, raw, ADAPTERS, "ds-epa-frs-facilities", created_by="test-loader")
    assert r["records"] == 2 and r["status"] == "candidate"
    fac = store.mint_entity("facility", "epa-frs", "990000000001")
    edges = graph.neighborhood(store, fac, statuses=graph.STATUSES)["edges"]
    assert [(e["predicate"], e["object"], e["status"]) for e in edges] == [("LOCATED_IN", "jurisdiction:US-DE", "candidate")]
    facts = [(f.key, f.value) for f in graph.facts_for(store, fac, statuses=graph.STATUSES)]
    assert sorted(v["program"] for k, v in facts if k == "listed_under_program_id") == ["RCRAINFO", "TRIS"]
    assert sorted(v["code"] for k, v in facts if k == "naics_code_as_listed") == ["999991", "999992"]
    assert [v for k, v in facts if k == "sic_code_as_listed"] == [{"code": "9991", "program": "TRIS", "id": "00000DETST1"}]
    assert "coordinates_as_reported" in dict(facts) and not any("nad83" in k for k, _ in facts)   # no datum claimed
    preds = {row[0] for row in store.db.execute("SELECT DISTINCT predicate FROM assertion")}
    assert not preds & {"SAME_AS", "HANDLES", "HOLDS_PERMIT", "RELEVANT_TO_ACTIVITY"}   # identity only; no judgement
    again = datasets.load(store, cat, raw, ADAPTERS, "ds-epa-frs-facilities", created_by="test-loader")
    assert again["assertions_proposed"] == 0


def test_a_new_adapter_version_reuses_bytes_fetched_recently_instead_of_asking_again(tmp_path, monkeypatch):
    cat, raw, site = load_catalog(), RawStore(tmp_path), Echo()
    clock = {"now": "2026-12-07T00:00:00+00:00"}
    def run():
        return Collector(cat, raw, site, ADAPTERS, live=True, clock=lambda: clock["now"]).collect("ds-epa-frs-facilities")
    first = run()
    monkeypatch.setattr(type(ADAPTERS["epa-frs"]), "version", "next")
    clock["now"] = "2026-12-08T00:00:00+00:00"
    second = run()
    assert second["state"] == "complete" and second["requests_made"] == 0 and len(site.calls) == 1
    assert second["artifacts"] == first["artifacts"] and second["job_key"] != first["job_key"]
    assert "reused" in second["reason"] and raw.records()[-1]["reused_from_job"] == first["job_key"]
    assert raw.records()[-1]["retrieved_at"] == "2026-12-07T00:00:00+00:00"     # when the bytes were really fetched
    monkeypatch.setattr(type(ADAPTERS["epa-frs"]), "version", "later")
    clock["now"] = "2026-12-30T00:00:00+00:00"                                    # too old to reuse: ask the source
    assert run()["requests_made"] == 1


def test_two_fetches_are_compared_added_no_longer_listed_and_changed(tmp_path):
    cat, raw, site = load_catalog(), RawStore(tmp_path), Echo()
    clock = {"now": "2026-12-07T00:00:00+00:00"}
    def run():
        return Collector(cat, raw, site, ADAPTERS, live=True, clock=lambda: clock["now"]).collect("ds-epa-frs-facilities")
    run()
    one = datasets.changes(cat, raw, ADAPTERS, "2026-01-01", None, ["chem"])["targets"][0]
    assert one["compared_with_the_previous_fetch"] is None                        # one copy: nothing compared
    moved = [FACS[1][:1] + ["9 NEW RD"] + FACS[1][2:]]                            # facility 1 changes address
    newcomer = ["SYNTHETIC WORKS E", "5 TEST RD", "TESTVILLE", "DE", "00005", "990000000005", "TEST", "03", "", ""]
    site.body = archive(facs=moved + [newcomer, FACS[3]],                         # facility 2 is gone
                        links=LINKS + [["TRIS", "00000DETST5", "990000000005", ""] + [""] * 9])
    clock["now"] = "2026-12-20T00:00:00+00:00"
    assert run()["changed"] is True
    cmp = datasets.changes(cat, raw, ADAPTERS, "2026-01-01", None, ["chem"])["targets"][0]["compared_with_the_previous_fetch"]
    assert cmp["previous_retrieved_at"] == "2026-12-07T00:00:00+00:00"
    assert cmp["added"] == {"count": 1, "ids": ["990000000005"]}
    assert cmp["no_longer_listed"] == {"count": 1, "ids": ["990000000002"]}
    assert cmp["changed"] == {"count": 1, "items": [{"id": "990000000001", "fields": ["LocationAddress"]}]}
    assert cmp["unchanged"] == 0 and "not a finding" in cmp["note"]


def test_the_program_column_is_read_under_the_documented_spelling_too(tmp_path):
    documented = ["PGM_SYS_ID", "PGM_SYS_ACRNM", "{}_CODE", "REGISTRY_ID"]
    _, _, r = collect(tmp_path, Echo(archive(code_head=documented)))
    assert [c["program"] for c in r["records"][0]["naics"]] == ["TRIS", "RCRAINFO"]

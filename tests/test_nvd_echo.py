"""NVD and EPA ECHO adapters and their bindings. Every record is synthetic."""
import csv
import io
import json
import zipfile
from pathlib import Path

import pytest

from cii import api, dashboard, datasets, graph
from cii.adapters import ADAPTERS
from cii.adapters.epa_echo import IDENTITY, SUMMARY, URL as ECHO_URL
from cii.catalog import load_catalog
from cii.collect import Collector, Response, check_url
from cii.raw import RawStore
from cii.store import EvidenceStore

FIX = Path(__file__).parent / "fixtures"
NVD = json.loads((FIX / "synthetic_nvd.json").read_text())
NOTICE = "This product uses the NVD API but is not endorsed or certified by the NVD."
SECRET = "nvd-k3y"


class Nvd:
    def __init__(self, pages=None):
        self.pages, self.calls, self.headers = pages or NVD, [], []

    def get(self, url, hosts, max_bytes, headers=None):
        check_url(url, hosts)
        self.calls.append(url)
        self.headers.append(headers)
        return Response(200, json.dumps(self.pages[url.rsplit("startIndex=", 1)[1]]).encode(), url)


def nvd(tmp_path, site, env=None):
    cat, raw, naps = load_catalog(), RawStore(tmp_path), []
    c = Collector(cat, raw, site, ADAPTERS, live=True, env=env or {}, sleep=naps.append)
    return cat, raw, naps, c.collect("ds-nvd-cve")


def test_nvd_asks_only_for_kev_cves_and_waits_six_seconds_between_requests(tmp_path):
    site = Nvd()
    cat, raw, naps, r = nvd(tmp_path, site)
    assert r["state"] == "complete" and r["requests_made"] == 2 and naps == [6]
    assert all("hasKev" in u and "resultsPerPage=2000" in u for u in site.calls) and site.headers == [None, None]
    assert cat.sources["nvd"].notice == NOTICE and ADAPTERS["nvd"].min_refresh_seconds == 7200


def test_nvd_key_goes_in_the_header_and_nowhere_else(tmp_path):
    site = Nvd()
    _, raw, _, r = nvd(tmp_path, site, {"CII_NVD_KEY": SECRET})
    assert site.headers == [{"apiKey": SECRET}] * 2
    assert SECRET not in json.dumps(r) + json.dumps(raw.records()) + "".join(site.calls)


def test_nvd_values_are_copied_as_given_and_descriptions_and_references_are_left_out(tmp_path):
    _, _, _, r = nvd(tmp_path, Nvd())
    a, b = r["records"]
    assert a["id"] == "CVE-1999-00001" and a["vulnStatus"] == "Analyzed" and a["lastModified"] == "2026-01-04T12:30:00.000"
    assert a["cvss"][0] == {"version": "3.1", "source": "synthetic@example.invalid", "type": "Primary", "baseScore": 9.8,
                            "baseSeverity": "CRITICAL", "vectorString": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}
    assert a["cvss"][1]["version"] == "2.0" and a["cvss"][1]["baseSeverity"] == "HIGH"     # v2 keeps severity one level up
    assert a["cwes"] == [{"source": "synthetic@example.invalid", "type": "Primary", "cwe": "CWE-000"}]
    assert a["cpe_count"] == 2 and all("not_vulnerable" not in c for c in a["cpes"])
    assert b["cvss"] == b["cwes"] == b["cpes"] == []                                         # not yet analysed: nothing invented
    assert "must be dropped" not in json.dumps(r["records"]) and "must-be-dropped" not in json.dumps(r["records"])


@pytest.mark.parametrize("change", [
    lambda p: p["0"].pop("totalResults"),
    lambda p: p["0"].update(totalResults=5000),                                  # more match than two pages return
    lambda p: p["0"]["vulnerabilities"][0]["cve"].update(id="not-a-cve"),
    lambda p: p["0"]["vulnerabilities"].append(p["0"]["vulnerabilities"][0]),    # repeated id
    lambda p: p["2000"].update(startIndex=0),                                    # the wrong page came back
    lambda p: p["0"]["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]["cvssData"].pop("baseScore"),
])
def test_an_unexpected_nvd_answer_is_refused_whole(tmp_path, change):
    pages = json.loads(json.dumps(NVD))
    change(pages)
    with pytest.raises(ValueError):
        nvd(tmp_path, Nvd(pages))


def test_nvd_facts_attach_to_the_same_vulnerability_kev_lists(tmp_path):
    cat, raw, _, _ = nvd(tmp_path, Nvd())
    store = EvidenceStore()
    r = datasets.load(store, cat, raw, ADAPTERS, "ds-nvd-cve", created_by="test-loader")
    assert r["records"] == 2 and r["status"] == "candidate"
    vuln = store.mint_entity("vulnerability", "cve", "CVE-1999-00001")           # the id the KEV loader mints too
    facts = [(f.key, f.value) for f in graph.facts_for(store, vuln, statuses=graph.STATUSES)]
    assert sorted(v["baseScore"] for k, v in facts if k == "nvd_cvss_as_published") == [9.8, 10.0]
    assert dict(facts)["nvd_status_as_published"] == "Analyzed" and dict(facts)["nvd_vulnerable_cpe_criteria"]["count"] == 2
    assert graph.facts_for(store, vuln) == [] and graph.neighborhood(store, vuln)["edges"] == []    # hidden until reviewed
    other = store.mint_entity("vulnerability", "cve", "CVE-1999-00002")
    assert "nvd_cvss_as_published" not in {f.key for f in graph.facts_for(store, other, statuses=graph.STATUSES)}
    assert datasets.iso("2026-01-04T12:30:00.000") == "2026-01-04"
    window = datasets.changes(cat, raw, ADAPTERS, "2026-01-03", None, ["it"])["targets"]
    assert [i["id"] for t in window if t["source_id"] == "nvd" for i in t["items"]] == ["CVE-1999-00001"]


def test_the_notice_nvd_asks_for_is_shown_by_the_api_and_the_page():
    cat = load_catalog()
    status, body = api.handle(api.Context(cat), "GET", "/v2/sectors")
    assert status == 200 and body["notices"] == [NOTICE]
    assert NOTICE in dashboard.render(cat, "2026-12-08")


# --- EPA ECHO -------------------------------------------------------------------------------
HEAD = [*IDENTITY, "FAC_STREET", *SUMMARY]
ROWS = [
    ["990000000001", "SYNTHETIC WORKS A", "DE", "Y", "1 TEST RD", "Y", "3", "01/15/2025", "1", "02/01/2025", "0", "", "0", "",
     "2", "Violation Identified"],
    ["990000000002", "SYNTHETIC WORKS B", "DE", "Y", "2 TEST RD", "N", "", "", "", "", "", "", "", "", "", ""],
    ["990000000003", "NOT IN TRI", "DE", "N", "3 TEST RD", "Y", "9", "", "", "", "", "", "", "", "", ""],
    ["990000000004", "OTHER STATE", "ZZ", "Y", "4 TEST RD", "Y", "9", "", "", "", "", "", "", "", "", ""],
]


def echo_zip(rows=ROWS, head=HEAD, name="ECHO_EXPORTER.csv") -> bytes:
    text = io.StringIO()
    w = csv.writer(text, quoting=csv.QUOTE_ALL)
    w.writerow(head)
    w.writerows(rows)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, text.getvalue())
    return out.getvalue()


class Echo:
    def __init__(self, body=None):
        self.body, self.calls = echo_zip() if body is None else body, []

    def get(self, url, hosts, max_bytes, headers=None):
        check_url(url, hosts)
        self.calls.append(url)
        return Response(200, self.body, url)


def echo(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True).collect("ds-epa-echo-facilities")


def test_echo_is_one_bulk_request_and_records_are_the_pilot_scope_as_given(tmp_path):
    site = Echo()
    cat, _, r = echo(tmp_path, site)
    assert r["state"] == "complete" and site.calls == [ECHO_URL]
    assert list(cat.sources["epa-echo"].hosts) == ["echo.epa.gov"] and "non-commercial" in cat.sources["epa-echo"].use_limit
    a, b = r["records"]
    assert a["REGISTRY_ID"] == "990000000001" and a["FAC_FORMAL_ACTION_COUNT"] == "0"      # the source's zero is a value
    assert a["FAC_DATE_LAST_INSPECTION"] == "01/15/2025" and "FAC_DATE_LAST_FORMAL_ACTION" not in a
    assert "FAC_INSPECTION_COUNT" not in b and "FAC_STREET" not in a                       # blank stays absent


@pytest.mark.parametrize("broken", [
    b"<html>moved</html>",
    echo_zip(name="OTHER.csv"),
    echo_zip(head=[c if c != "FAC_COMPLIANCE_STATUS" else "STATUS" for c in HEAD]),
    echo_zip(rows=[ROWS[0], ROWS[0]]),
    echo_zip(rows=[["abc"] + ROWS[0][1:]]),
])
def test_an_unexpected_echo_file_is_refused_whole(tmp_path, broken):
    with pytest.raises(ValueError):
        echo(tmp_path, Echo(broken))


def test_echo_figures_load_as_reported_facts_on_the_frs_facility_and_assert_no_event(tmp_path):
    cat, raw, _ = echo(tmp_path, Echo())
    store = EvidenceStore()
    r = datasets.load(store, cat, raw, ADAPTERS, "ds-epa-echo-facilities", created_by="test-loader")
    assert r["records"] == 2 and r["status"] == "candidate"
    fac = store.mint_entity("facility", "epa-frs", "990000000001")               # the entity the FRS loader mints
    facts = {f.key: f.value for f in graph.facts_for(store, fac, statuses=graph.STATUSES)}
    assert facts["echo_compliance_status_as_reported"] == "Violation Identified"
    assert facts["echo_formal_enforcement_actions_last_5_years_as_reported"] == "0"
    assert "echo_date_of_last_formal_action_as_reported" not in facts
    assert all(k.endswith("_as_reported") or k == "source_record_sha256" for k in facts)
    assert store.db.execute("SELECT COUNT(*) FROM assertion WHERE kind = 'edge'").fetchone()[0] == 0
    kinds = {row[0] for row in store.db.execute("SELECT DISTINCT kind FROM entity")}
    assert kinds == {"facility"}                                                  # no violation, action or permit entity
    assert "not a determination that a violation" in datasets.modules.binding("epa-echo").caveat

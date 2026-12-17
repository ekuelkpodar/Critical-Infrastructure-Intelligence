import dataclasses
import json
from pathlib import Path

import pytest

from cii.adapters import ADAPTERS
from cii.adapters.cisa_kev import FEED
from cii.catalog import load_catalog
from cii.collect import Collector, Response, check_url
from cii.models import Source
from cii.raw import RawStore

BODY = (Path(__file__).parent / "fixtures" / "synthetic_kev.json").read_bytes()


class OneFile:
    def __init__(self):
        self.calls = []

    def get(self, url, hosts, max_bytes):
        self.calls.append(url)
        return Response(200, BODY, url)


def test_every_adapter_names_a_registered_source_and_allowlisted_urls():
    cat = load_catalog()
    for sid, adapter in ADAPTERS.items():
        assert adapter.source_id == sid and sid in cat.sources
        for t in (t for t in cat.targets.values() if t.source_id == sid):
            for url in adapter.requests(t):
                check_url(url, cat.sources[sid].hosts)


def test_kev_is_blocked_until_a_person_verifies_the_source(tmp_path):
    cat = load_catalog()
    src = {**cat.sources["cisa-kev"].model_dump(mode="json"), "status": "candidate", "rights_status": "unreviewed",
           "adapter_status": "none"}
    cat = dataclasses.replace(cat, sources={**cat.sources, "cisa-kev": Source.model_validate(src)})
    t = OneFile()
    r = Collector(cat, RawStore(tmp_path), t, ADAPTERS, live=True).collect("ds-cisa-kev")
    assert r["state"] == "blocked" and "must verify" in r["reason"] and t.calls == []


def test_kev_end_to_end_on_a_synthetic_file(tmp_path):
    cat = load_catalog()
    src = {**cat.sources["cisa-kev"].model_dump(mode="json"), "status": "verified", "rights_status": "approved"}
    cat = dataclasses.replace(cat, sources={**cat.sources, "cisa-kev": Source.model_validate(src)})
    t = OneFile()
    r = Collector(cat, RawStore(tmp_path), t, ADAPTERS, live=True).collect("ds-cisa-kev")
    assert r["state"] == "complete" and t.calls == [FEED]
    assert [x["cveID"] for x in r["records"]] == ["CVE-1999-00001", "CVE-1999-00002"]
    assert r["records"][0]["knownRansomwareCampaignUse"] == "Unknown" and "notes" not in r["records"][1]
    assert "title" not in r["records"][0]  # only schema fields pass through


@pytest.mark.parametrize("mutate,message", [
    (lambda d: d.pop("count"), "top-level"),
    (lambda d: d.update(count=5), "count does not match"),
    (lambda d: d["vulnerabilities"][0].pop("dueDate"), "missing dueDate"),
    (lambda d: d["vulnerabilities"][0].update(cveID="<script>"), "invalid or repeated"),
    (lambda d: d["vulnerabilities"][1].update(cveID="CVE-1999-00001"), "invalid or repeated"),
    (lambda d: d["vulnerabilities"][0].update(product=["x"]), "missing product"),
])
def test_kev_refuses_malformed_feeds_whole(mutate, message):
    doc = json.loads(BODY)
    mutate(doc)
    target = load_catalog().targets["ds-cisa-kev"]
    with pytest.raises(ValueError, match=message):
        ADAPTERS["cisa-kev"].normalize(target, [json.dumps(doc).encode()])


# --- openFDA and EIA -------------------------------------------------------

FDA = json.loads((Path(__file__).parent / "fixtures" / "synthetic_openfda.json").read_text())
EIA = (Path(__file__).parent / "fixtures" / "synthetic_eia.json").read_bytes()
SECRET = "k3y/with+odd=chars"


class Api:
    """Answers by URL; remembers exactly what was asked."""

    def __init__(self, status=200):
        self.calls, self.headers, self.status = [], [], status

    def get(self, url, hosts, max_bytes, headers=None):
        check_url(url, hosts)
        self.calls.append(url)
        self.headers.append(headers)
        if self.status != 200:
            return Response(self.status, b"", url)
        if "api.eia.gov" in url:
            return Response(200, EIA, url)
        category = url.split("api.fda.gov/")[1].split("/")[0]
        return Response(200, json.dumps(FDA[category]).encode(), url)


def collector(tmp_path, api, env):
    return Collector(load_catalog(), RawStore(tmp_path), api, ADAPTERS, live=True, env=env)


def test_openfda_runs_without_a_key_and_keeps_only_listed_fields(tmp_path):
    api = Api()
    r = collector(tmp_path, api, {}).collect("ds-openfda-enforcement")
    assert r["state"] == "complete" and r["requests_made"] == 3 and all("api_key" not in u for u in api.calls)
    assert [x["category"] for x in r["records"]] == ["drug", "drug", "device", "device", "food", "food"]
    assert all("openfda" not in x and "more_code_info" not in x for x in r["records"])
    assert r["records"][0]["recall_number"] == "X-DR-0001-1999" and r["records"][0]["source_total"] == 2
    assert "recall_number" not in r["records"][5]      # the source leaves some empty; it stays absent
    # One fixed window of report dates per category, at the documented page maximum; never "the most recent".
    assert all("search=report_date:[20260901+TO+20261130]" in u and u.endswith("&limit=1000") for u in api.calls)
    assert {(x["window_from"], x["window_to"]) for x in r["records"]} == {("20260901", "20261130")}


@pytest.mark.parametrize("change", [
    lambda d: d["meta"]["results"].update(total=1001),            # more match than one page returns: a partial window
    lambda d: d["meta"]["results"].pop("total"),
    lambda d: d["results"][0].update(report_date="20261201"),     # dated outside the window asked for
    lambda d: d["results"][0].update(report_date="20260831"),
])
def test_openfda_refuses_a_partial_window_or_a_record_outside_it(tmp_path, change):
    doc = json.loads(json.dumps(FDA["drug"]))
    change(doc)
    class Changed:
        def get(self, url, hosts, max_bytes, headers=None):
            return Response(200, json.dumps(doc if "/drug/" in url else FDA["device" if "/device/" in url else "food"]).encode(), url)
    with pytest.raises(ValueError):
        collector(tmp_path, Changed(), {}).collect("ds-openfda-enforcement")


def test_a_key_is_sent_but_never_recorded(tmp_path):
    api, raw = Api(), RawStore(tmp_path)
    c = Collector(load_catalog(), raw, api, ADAPTERS, live=True, env={"CII_OPENFDA_KEY": SECRET, "CII_EIA_KEY": SECRET})
    results = [c.collect("ds-openfda-enforcement"), c.collect("ds-eia-open-data")]
    assert all("api_key=k3y%2Fwith%2Bodd%3Dchars" in u for u in api.calls[:3]) and len(api.calls) == 4
    assert "api_key" not in api.calls[3] and api.headers[3] == {"X-Api-Key": SECRET} and api.headers[:3] == [None] * 3
    written = json.dumps(results) + json.dumps(raw.records())
    assert SECRET not in written and "k3y%2F" not in written and "api_key" not in written


def test_a_key_does_not_leak_through_an_error(tmp_path):
    class Fails:
        def get(self, url, hosts, max_bytes, headers=None):
            from cii.collect import CollectError
            raise CollectError(f"network error contacting {url} with {headers}")
    raw = RawStore(tmp_path)
    r = Collector(load_catalog(), raw, Fails(), ADAPTERS, live=True, retries=0,
                  env={"CII_EIA_KEY": SECRET}).collect("ds-eia-open-data")
    assert r["state"] == "partial" and "[key]" in r["reason"]
    assert SECRET not in json.dumps(r) + json.dumps(raw.records()) and "k3y%2F" not in json.dumps(raw.records())


def test_eia_is_blocked_without_a_key_and_makes_no_request(tmp_path):
    api = Api()
    r = collector(tmp_path, api, {}).collect("ds-eia-open-data")
    assert r["state"] == "blocked" and "CII_EIA_KEY" in r["reason"] and api.calls == []


def test_eia_end_to_end_on_a_synthetic_file(tmp_path):
    api = Api()
    r = collector(tmp_path, api, {"CII_EIA_KEY": SECRET}).collect("ds-eia-open-data")
    assert r["state"] == "complete" and r["requests_made"] == 1
    a, b = r["records"]
    assert a["plantCode"] == "99991" and a["generation"] == "123.4" and "nested" not in a
    assert "generation" not in b                       # a missing value stays missing
    assert a["source_total"] == 3 and a["truncated"]   # the source reports more rows than were returned


def test_a_forbidden_answer_is_not_retried(tmp_path):
    api = Api(status=403)
    r = collector(tmp_path, api, {"CII_EIA_KEY": SECRET}).collect("ds-eia-open-data")
    assert r["state"] == "partial" and r["reason"] == "HTTP 403" and len(api.calls) == 1


@pytest.mark.parametrize("target,env,broken", [
    ("ds-openfda-enforcement", {}, b'{"results": []}'),
    ("ds-openfda-enforcement", {}, b'{"meta": {}, "results": [{"recall_number": "X"}]}'),
    ("ds-eia-open-data", {"CII_EIA_KEY": "k"}, b'{"response": {"data": [{"period": "1999"}]}}'),
    ("ds-eia-open-data", {"CII_EIA_KEY": "k"}, b'{"error": "synthetic"}'),
])
def test_malformed_payloads_are_refused_whole(tmp_path, target, env, broken):
    class Bad:
        def get(self, url, hosts, max_bytes, headers=None):
            return Response(200, broken, url)
    with pytest.raises(ValueError):
        collector(tmp_path, Bad(), env).collect(target)


# --- refresh ---------------------------------------------------------------

class Feed:
    def __init__(self, bodies):
        self.bodies, self.calls = list(bodies), 0

    def get(self, url, hosts, max_bytes, headers=None):
        self.calls += 1
        return Response(200, self.bodies.pop(0), url)


def kev(n):
    doc = json.loads(BODY)
    doc["catalogVersion"] = f"1999.01.0{n}"
    return json.dumps(doc).encode()


def test_a_finished_job_is_read_again_and_says_whether_it_changed(tmp_path):
    now = {"t": "1999-01-01T00:00:00+00:00"}
    feed, raw = Feed([kev(1), kev(1), kev(2)]), RawStore(tmp_path)
    c = Collector(load_catalog(), raw, feed, ADAPTERS, live=True, clock=lambda: now["t"])
    out = []
    for day in ("01", "02", "03"):
        now["t"] = f"1999-01-{day}T00:00:00+00:00"
        out.append(c.collect("ds-cisa-kev"))
    a, b, d = out
    assert feed.calls == 3 and [x["run"] for x in (a, b, d)] == [0, 1, 2]
    assert (a["changed"], b["changed"], d["changed"]) == (None, False, True)
    assert d["previous_content_hash"] == b["content_hash"] == a["content_hash"] != d["content_hash"]
    assert d["records"][0]["catalog_version"] == "1999.01.02"
    assert raw.get(a["artifacts"][0]) == kev(1)        # the earlier response is still held


def test_a_fresh_copy_is_not_asked_for_again(tmp_path):
    feed = Feed([kev(1)])
    c = Collector(load_catalog(), RawStore(tmp_path), feed, ADAPTERS, live=True,
                  clock=lambda: "1999-01-01T00:10:00+00:00")
    a, b = c.collect("ds-cisa-kev"), c.collect("ds-cisa-kev")
    assert feed.calls == 1 and b["requests_made"] == 0 and "not asked again" in b["reason"]
    assert b["content_hash"] == a["content_hash"] and b["records"] == a["records"]


def test_an_unfinished_run_is_resumed_not_restarted(tmp_path):
    class Flaky(Api):
        def get(self, url, hosts, max_bytes, headers=None):
            if "/food/" in url and not self.calls.count(url):
                self.calls.append(url)
                return Response(404, b"", url)
            return super().get(url, hosts, max_bytes, headers)
    api = Flaky()
    c = collector(tmp_path, api, {})
    first, second = c.collect("ds-openfda-enforcement"), c.collect("ds-openfda-enforcement")
    assert first["state"] == "partial" and second["state"] == "complete" and second["run"] == 0
    assert second["requests_made"] == 1 and len(api.calls) == 4   # only the missing page was asked for again

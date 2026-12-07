"""Collector tests. All sources, hosts and payloads are synthetic; no network is used."""
import dataclasses
import io
import json
import urllib.error

import pytest

from cii.catalog import load_catalog
from cii.collect import CollectError, Collector, HttpTransport, Refused, Response, check_url
from cii.models import Source
from cii.raw import RawStore, RawStoreError
from cii.store import EvidenceStore

TARGET = "ds-epa-echo-facilities"
HOST = "synthetic.example"


class FakeAdapter:
    source_id, name, version = "epa-echo", "fake", "1"

    def __init__(self, pages=2):
        self.pages = pages

    def requests(self, target):
        return [f"https://{HOST}/{target.locator}?page={n}" for n in range(1, self.pages + 1)]

    def normalize(self, target, bodies):
        return [row for b in bodies for row in json.loads(b)["rows"]]


class FakeTransport:
    def __init__(self, script=None):
        self.calls, self.script = [], script or {}

    def get(self, url, hosts, max_bytes):
        self.calls.append(url)
        step = self.script.get(url)
        if isinstance(step, list):
            step = step.pop(0) if len(step) > 1 else step[0]
        if isinstance(step, Exception):
            raise step
        if isinstance(step, int) and step != 200:
            return Response(step, b"", url)
        return Response(200, json.dumps({"rows": [{"url": url}]}).encode(), url)


def catalog(**changes):
    cat = load_catalog()
    base = cat.sources["epa-echo"].model_dump(mode="json")
    base.update({"hosts": [HOST], "status": "verified", "rights_status": "approved", **changes})
    return dataclasses.replace(cat, sources={**cat.sources, "epa-echo": Source.model_validate(base)})


def collector(tmp_path, transport=None, cat=None, **kw):
    kw.setdefault("live", True)
    return Collector(cat or catalog(), RawStore(tmp_path / "raw"), transport or FakeTransport(),
                     {"epa-echo": FakeAdapter()}, clock=lambda: "2026-12-06T00:00:00+00:00", **kw)


def test_shipped_catalog_blocks_every_target(tmp_path):
    t = FakeTransport()
    c = Collector(load_catalog(), RawStore(tmp_path / "raw"), t, {"epa-echo": FakeAdapter()}, live=True)
    for tid in c.catalog.targets:
        assert c.collect(tid)["state"] == "blocked"
    assert t.calls == [] and c.raw.records() == []


@pytest.mark.parametrize("kw,cat_changes,reason", [
    ({"live": False}, {}, "live collection was not requested"),
    ({}, {"status": "candidate", "rights_status": "unreviewed"}, "must verify"),
    ({}, {"rights_status": "metadata_only"}, "needs 'approved'"),
    ({}, {"status": "blocked"}, "is blocked"),
])
def test_gates(tmp_path, kw, cat_changes, reason):
    t = FakeTransport()
    r = collector(tmp_path, t, catalog(**cat_changes), **kw).collect(TARGET)
    assert r["state"] == "blocked" and reason in r["reason"] and t.calls == []


def test_law_and_missing_adapter_are_refused(tmp_path):
    c = collector(tmp_path)
    assert "RegKG" in c.collect("cfr-40-68")["reason"]
    assert "no adapter" in c.collect("ds-cisa-kev")["reason"] or "must verify" in c.collect("ds-cisa-kev")["reason"]


def test_complete_run_writes_hashed_artifacts_and_manifest(tmp_path):
    store = EvidenceStore()
    c = collector(tmp_path)
    r = c.collect(TARGET, store=store)
    assert r["state"] == "complete" and r["requests_made"] == 2 and len(r["artifacts"]) == 2
    assert [row["url"] for row in r["records"]] == FakeAdapter().requests(c.catalog.targets[TARGET])
    recs = c.raw.records()
    assert all(x["ok"] and x["sha256"] and x["retrieved_at"] and x["adapter_version"] == "1" for x in recs)
    assert c.raw.verify() == []
    assert store.target_states()[TARGET] == {"state": "complete", "maturity": 2, "content_hash": r["content_hash"]}


def test_failure_is_partial_then_resume_fetches_only_what_is_missing(tmp_path):
    page2 = f"https://{HOST}/facility-search?page=2"
    t = FakeTransport({page2: 403})
    first = collector(tmp_path, t).collect(TARGET)
    assert first["state"] == "partial" and first["reason"] == "HTTP 403"
    assert t.calls.count(page2) == 1  # a 403 is never retried

    t2 = FakeTransport()
    second = collector(tmp_path, t2).collect(TARGET)
    assert second["state"] == "complete" and t2.calls == [page2]
    assert second["artifacts"][0] == first["artifacts"][0]

    t3 = FakeTransport()
    third = collector(tmp_path, t3).collect(TARGET)
    assert third["state"] == "complete" and t3.calls == [] and third["content_hash"] == second["content_hash"]


def test_server_errors_retry_within_limit(tmp_path):
    page1 = f"https://{HOST}/facility-search?page=1"
    t = FakeTransport({page1: [500, CollectError("timeout"), 200]})
    assert collector(tmp_path, t).collect(TARGET)["state"] == "complete"
    t = FakeTransport({page1: 500})
    r = collector(tmp_path / "b", t).collect(TARGET)
    assert r["state"] == "partial" and t.calls.count(page1) == 3


def test_request_cap_is_our_limit_not_a_source_failure(tmp_path):
    c = collector(tmp_path, max_requests_per_source=1)
    r = c.collect(TARGET)
    assert r["state"] == "partial" and "request cap" in r["reason"] and r["requests_made"] == 1
    assert [x["ok"] for x in c.raw.records()] == [True]  # no failure recorded against the source


@pytest.mark.parametrize("url", [
    "http://synthetic.example/x", "https://evil.example/x", "https://synthetic.example.evil.example/x",
    "https://user:pw@synthetic.example/x", "https://synthetic.example:8443/x", "https://127.0.0.1/x",
    "file:///etc/passwd", "https://synthetic.example@evil.example/x",
])
def test_url_policy(url):
    with pytest.raises(Refused):
        check_url(url, [HOST])


def test_redirect_off_the_allowlist_is_refused():
    t = HttpTransport()

    def fake_open(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 302, "Found", {"Location": "https://evil.example/steal"}, io.BytesIO())
    t._opener.open = fake_open
    with pytest.raises(Refused, match="allowlist"):
        t.get(f"https://{HOST}/a", [HOST], 1000)


def test_response_size_cap():
    t = HttpTransport()

    class Big(io.BytesIO):
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
    t._opener.open = lambda req, timeout: Big(b"x" * 2000)
    with pytest.raises(CollectError, match="cap"):
        t.get(f"https://{HOST}/a", [HOST], 1000)


def test_raw_store_detects_tampering(tmp_path):
    raw = RawStore(tmp_path)
    sha = raw.put(b"synthetic")
    assert raw.put(b"synthetic") == sha and raw.get(sha) == b"synthetic"
    raw.record({"sha256": sha})
    path = raw._path(sha)
    path.chmod(0o644)
    path.write_bytes(b"changed")
    with pytest.raises(RawStoreError):
        raw.get(sha)
    assert raw.verify() and "does not match" in raw.verify()[0]


def test_a_dropped_connection_is_a_source_failure_not_a_crash(monkeypatch):
    import http.client
    from cii.collect import CollectError, HttpTransport
    t = HttpTransport()

    def dropped(req, timeout):
        raise http.client.RemoteDisconnected("Remote end closed connection without response")
    monkeypatch.setattr(t._opener, "open", dropped)
    with pytest.raises(CollectError, match="network error"):
        t.get("https://example.gov/x", ["example.gov"], 1000)

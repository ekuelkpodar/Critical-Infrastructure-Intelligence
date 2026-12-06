import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from cii import api
from cii.catalog import load_catalog
from cii.chem import load_facility_records
from cii.store import EvidenceStore

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "synthetic_chem_facilities.json").read_text())


@pytest.fixture(scope="module")
def ctx():
    store = EvidenceStore()
    load_facility_records(store, FIXTURE["facilities"], source_id="synthetic-source", artifact_id="sha256:synthetic",
                          observed_at="2026-01-01", created_by="loader", method="adapter:synthetic@1")
    return api.Context(load_catalog(), store)


def get(ctx, target):
    status, body = api.handle(ctx, "GET", target)
    assert body["request_id"]
    return status, body.get("data"), body.get("error")


def test_sectors_and_cursor_pagination(ctx):
    seen, cursor = [], ""
    while True:
        status, data, _ = get(ctx, f"/v2/sectors?limit=7&cursor={cursor}")
        assert status == 200 and data["total"] == 16
        seen += [i["sector_id"] for i in data["items"]]
        cursor = data["next_cursor"]
        if not cursor:
            break
    assert len(seen) == 16 and seen == sorted(set(seen))


def test_coverage_plan_and_sources(ctx):
    _, cov, _ = get(ctx, "/v2/sectors/chem/coverage?as_of=2026-12-06")
    assert cov["layers"]["federal"]["selected_targets"] == 11 and cov["regkg_consulted"] is False
    _, plan, _ = get(ctx, "/v2/plan?sector=chem,water")
    assert plan["sectors"] == ["chem", "water"] and plan["dry_run"] is True
    _, src, _ = get(ctx, "/v2/sources?limit=100")
    text = json.dumps(src).lower()
    assert src["total"] == 57 and not any(w in text for w in ("password", "token", "secret", "api_key="))


def test_candidates_never_leave_through_the_api(ctx):
    fac = ctx.store.mint_entity("facility", "synthetic-frs", "SYN-0001")
    _, nb, _ = get(ctx, f"/v2/graph/neighborhood?start={fac}&depth=2")
    assert nb["edges"] == [] and nb["statuses"] == ["reviewed", "approved"]
    _, ent, _ = get(ctx, f"/v2/entities/{fac}")
    assert ent["entity"]["label"] == "Synthetic Test Plant Alpha" and ent["facts"] == []
    # no parameter widens it
    _, nb2, _ = get(ctx, f"/v2/graph/neighborhood?start={fac}&statuses=candidate&include_candidates=1")
    assert nb2["edges"] == []


@pytest.mark.parametrize("target,status,code", [
    ("/v2/sectors/space", 404, "not_found"),
    ("/v2/sectors?limit=1000", 400, "bad_parameter"),
    ("/v2/sectors/chem/coverage?as_of=yesterday", 400, "bad_parameter"),
    ("/v2/graph/neighborhood?start=x&depth=9", 400, "bad_parameter"),
    ("/v2/graph/neighborhood", 400, "bad_parameter"),
    ("/v2/entities/ent-none", 404, "not_found"),
    ("/v2/regkg", 503, "regkg_not_configured"),
    ("/v1/sectors", 404, "not_found"),
    ("/v2/../etc/passwd", 404, "not_found"),
])
def test_predictable_errors(ctx, target, status, code):
    got, _, error = get(ctx, target)
    assert got == status and error["code"] == code


def test_writes_are_refused(ctx):
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        status, body = api.handle(ctx, method, "/v2/sectors")
        assert status == 405 and body["error"]["code"] == "method_not_allowed"


def test_refuses_non_loopback_bind(ctx):
    for host in ("0.0.0.0", "192.168.1.5", "example.com", "::"):
        with pytest.raises(ValueError, match="loopback-only"):
            api.make_server(ctx, host, 0)


def test_over_real_http(ctx):
    server = api.make_server(ctx, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(base + "/v2/sectors/water", timeout=5) as r:
            assert r.status == 200 and r.headers["X-Request-Id"]
            assert json.load(r)["data"]["sector"]["label"] == "Water and Wastewater Systems"
        fac = ctx.store.mint_entity("facility", "synthetic-frs", "SYN-0002")
        with opener.open(f"{base}/v2/entities/{fac}", timeout=5) as r:
            assert json.load(r)["data"]["entity"]["kind"] == "facility"
        with pytest.raises(urllib.error.HTTPError) as e:
            opener.open(urllib.request.Request(base + "/v2/sectors", method="POST", data=b"{}"), timeout=5)
        assert e.value.code == 405
    finally:
        server.shutdown()
        server.server_close()

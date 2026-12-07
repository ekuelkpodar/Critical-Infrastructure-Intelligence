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

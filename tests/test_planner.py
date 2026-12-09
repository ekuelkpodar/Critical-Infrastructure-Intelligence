import socket
import sqlite3

import pytest

from cii.catalog import load_catalog
from cii.cli import main
from cii.planner import build_plan


@pytest.fixture(scope="module")
def cat():
    return load_catalog()


def test_same_input_same_hash(cat):
    a = build_plan(cat, ["water", "chem", "energy"])
    b = build_plan(load_catalog(), ["energy", "chem", "water", "chem"])
    assert a["plan_hash"] == b["plan_hash"]
    assert a == b
    assert build_plan(cat, ["water"])["plan_hash"] != a["plan_hash"]


def test_shared_targets_become_one_job(cat):
    plan = build_plan(cat, ["energy", "trans"])
    jobs = {j["locator"]: j for j in plan["jobs"]}
    assert jobs["title:49/part:192"]["sectors"] == ["energy", "trans"]
    assert len([j for j in plan["jobs"] if j["locator"] == "title:49/part:192"]) == 1
    assert plan["target_references"] - plan["job_count"] == plan["deduplicated"] > 0


def test_section_rides_with_its_part(cat):
    alone = build_plan(cat, ["chem"])
    assert any(j["locator"].endswith("section:1910.119") for j in alone["jobs"])
    merged = build_plan(cat, ["chem", "crit-mfg"])
    part = next(j for j in merged["jobs"] if j["locator"] == "title:29/part:1910")
    assert part["target_ids"] == ["cfr-29-1910", "cfr-29-1910-119"]
    assert part["priority"] == 1
    assert not any("section:" in j["locator"] for j in merged["jobs"])


def test_all_sectors_reverse_mapping_is_complete(cat):
    plan = build_plan(cat, sorted(cat.profiles))
    planned = {t for j in plan["jobs"] for t in j["target_ids"]}
    assert planned == set(cat.targets)
    for j in plan["jobs"]:
        for sid in j["sectors"]:
            linked = {l.target_id for l in cat.profiles[sid].targets}
            assert linked & set(j["target_ids"])


def test_only_jobs_on_approved_sources_are_ready(cat):
    plan = build_plan(cat, sorted(cat.profiles))
    ready = {j["source_id"] for j in plan["jobs"] if j.get("readiness") == "ready"}
    # "ready" means the source is verified with rights approved; it does not mean an adapter exists.
    assert ready == {"cisa-kev", "eia", "openfda", "epa-frs", "nvd", "epa-echo", "epa-sdwis", "fdic-bankfind",
                     "cms-provider-data", "bts", "census-cbp", "fema", "nrc-adams", "usaspending", "gsa-buildings", "usace-nid", "fcc-opendata"} and plan["readiness"]["ready"] == 19


def test_dry_run_makes_no_network_requests_or_writes(monkeypatch, tmp_path, capsys):
    def no_network(*a, **k):
        raise AssertionError("network access attempted during dry run")
    monkeypatch.setattr(socket, "socket", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    monkeypatch.setattr(sqlite3, "connect", no_network)
    monkeypatch.chdir(tmp_path)
    assert main(["sector-plan", "--dry-run", "--all", "--json"]) == 0
    assert '"dry_run": true' in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_plan_requires_dry_run():
    with pytest.raises(SystemExit, match="only --dry-run"):
        main(["sector-plan", "--all"])

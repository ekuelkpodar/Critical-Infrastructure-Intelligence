"""The IT sector module, sector analytics, the maturity registry and the endpoints that serve them.

The corpus is the synthetic one, so every number here is about hand-written fixtures."""
from pathlib import Path

import pytest

from cii import api, evaluate, graph, modules, query, status
from cii.adapters import ADAPTERS
from cii.catalog import load_catalog
from cii.cli import main
from cii.modules import Analytic, Module
from cii.sectors.it import CpeName, parse_cpe

ROOT = Path(__file__).parent.parent
GOLD = ROOT / "eval" / "gold.yaml"
ALL = graph.STATUSES
MODULES = ("chem", "comm-fac", "comms", "crit-mfg", "dams", "dib", "emerg", "energy", "fin", "food-ag", "gov-fac", "health", "it", "nuclear", "trans", "water")
NOTHING_IN_FIXTURES = {"exploited-ransomware-by-vendor", "chemical-manufacturing-with-violation-status"}


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    cat = load_catalog()
    gold = evaluate.load_gold(GOLD)
    store, raw = evaluate.build_corpus(gold, cat, ADAPTERS, tmp_path_factory.mktemp("corpus"))
    return cat, store, raw, status.fixture_sources(cat, gold)


def test_it_relies_on_the_cyber_engines_sources_and_binds_none_of_its_own():
    it = modules.load_all()["it"]
    assert it.sector_ids == ("it",) and not it.datasets and it.consumes == ("cisa-kev", "nvd")
    assert modules.owner("cisa-kev").module_id == "cyber" and modules.owner("nvd").module_id == "cyber"
    assert not it.ontology.kinds                       # no kind nothing mints
    assert it.describe()["consumes"] == ["cisa-kev", "nvd"] and "exploited-by-vendor" in it.describe()["analytics"]
    assert modules.check(load_catalog()) == []


def test_cpe_names_are_read_exactly_or_refused():
    c = parse_cpe("cpe:2.3:a:example_vendor:example_product:1.0:*:*:*:*:*:*:*")
    assert isinstance(c, CpeName) and (c.part, c.vendor, c.product, c.version) == ("a", "example_vendor", "example_product", "1.0")
    assert c.part_label == "application" and c.update == "*"
    assert parse_cpe(r"cpe:2.3:o:v:a\:b:-:*:*:*:*:*:*:*").product == r"a\:b"      # an escaped colon stays in the value
    for bad in ("cpe:/a:vendor:product:1.0", "cpe:2.3:a:v:p:1.0", "cpe:2.3:x:v:p:1:*:*:*:*:*:*:*",
                "cpe:2.3:a:v::1:*:*:*:*:*:*:*", "", "cpe:2.3:a:v:p:1:*:*:*:*:*:*:*:extra"):
        with pytest.raises(ValueError):
            parse_cpe(bad)


def test_every_cpe_string_the_nvd_fixture_carries_parses(corpus):
    _, store, _, _ = corpus
    import json
    rows = store.db.execute("SELECT object FROM assertion WHERE predicate = 'nvd_vulnerable_cpe_criteria'").fetchall()
    listed = [c for r in rows for c in json.loads(r["object"])["listed"]]
    assert listed and all(parse_cpe(c).part in "aoh" for c in listed)
    # The engine cuts three names out of each identifier; they must be the ones this module's schema reads.
    from cii.adapters.nvd import cpe_identifier
    each = [json.loads(r["object"]) for r in store.db.execute(
        "SELECT object FROM assertion WHERE predicate = 'nvd_vulnerable_cpe_as_published'")]
    assert sorted(e["criteria"] for e in each) == sorted(listed)
    for e in each:
        name = parse_cpe(e["criteria"])
        assert (e["part"], e["vendor"], e["product"]) == (name.part, name.vendor, name.product)
        assert e["vendor_and_product"] in e["criteria"]             # a piece of the string, not a rewording
    odd = r"cpe:2.3:o:v:a\:b:-:*:*:*:*:*:*:*"
    assert cpe_identifier(odd)["product"] == parse_cpe(odd).product == r"a\:b"
    for bad in ("cpe:/a:vendor:product:1.0", "cpe:2.3:x:v:p:1:*:*:*:*:*:*:*", "cpe:2.3:a:v::1:*:*:*:*:*:*:*", ""):
        assert cpe_identifier(bad) == {"criteria": bad}             # kept whole; nothing is cut from it or guessed


def test_the_registry_refuses_a_sector_leaning_on_another_sector_and_unexplained_analytics(monkeypatch):
    cat = load_catalog()
    ok = Analytic("q", "t", kind="vulnerability", sources=("cisa-kev",), caveat="c")
    def problems(**kw):
        m = Module(module_id="probe", kind="sector", version="1", summary="", **{"sector_ids": ("it",), **kw})
        monkeypatch.setitem(modules._modules, "probe", m)        # checked, never registered
        return modules.check(cat)
    assert problems(consumes=("cisa-kev",), analytics=(ok,)) == []
    assert any("no engine binds" in p for p in problems(consumes=("epa-frs",)))            # chem owns it
    assert any("unknown source" in p for p in problems(consumes=("nope",)))
    assert any("does not list" in p for p in problems(consumes=("cisa-kev",), sector_ids=("dams",)))
    assert any("must rest on sources" in p for p in problems(analytics=(ok,)))             # uses a source it never declared
    assert any("needs a caveat" in p for p in problems(consumes=("cisa-kev",), analytics=(
        Analytic("q", "t", kind="vulnerability", sources=("cisa-kev",)),)))
    assert any("unknown kind" in p for p in problems(consumes=("cisa-kev",), analytics=(
        Analytic("q", "t", kind="gizmo", sources=("cisa-kev",), caveat="c"),)))
    monkeypatch.delitem(modules._modules, "probe")
    with pytest.raises(modules.ModuleError):                                              # an engine owns, never consumes
        modules.register(Module(module_id="e2", kind="engine", version="1", summary="", consumes=("nvd",)))
    with pytest.raises(modules.ModuleError):
        modules.register(Module(module_id="s2", kind="sector", version="1", summary="", sector_ids=("dams",),
                                analytics=(ok, ok)))
    assert "e2" not in modules.load_all() and "s2" not in modules.load_all()


def test_every_declared_analytic_runs_and_answers_only_from_its_own_sources(corpus):
    _, store, _, _ = corpus
    seen = 0
    for m in modules.load_all().values():
        for a in m.analytics:
            out = query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
            assert out["sources"] == sorted(a.sources), a.analytic_id
            # Two questions have no matching record in the hand-written fixtures; they run and answer "none held".
            assert (out["matched"] > 0) != (a.analytic_id in NOTHING_IN_FIXTURES), a.analytic_id
            cited = {c["source_id"] for r in out["results"] for c in r["matched"]}
            assert cited <= set(a.sources)
            assert query.find(store, a.kind, a.where, a.follow, query.REVIEWED, 10, a.count_by,
                              sources=a.sources)["matched"] == 0          # nothing is reviewed: no answer
            seen += 1
    assert seen >= 24


def test_a_source_scope_hides_evidence_from_other_sources(corpus):
    _, store, _, _ = corpus
    everything = query.find(store, "vulnerability", ["nvd_cvss_as_published.baseScore>=9"], statuses=ALL)
    assert everything["matched"] == 1 and everything["sources"] is None
    assert query.find(store, "vulnerability", ["nvd_cvss_as_published.baseScore>=9"], statuses=ALL,
                      sources=["cisa-kev"])["matched"] == 0                 # the score is NVD's
    reach = query.find(store, "vulnerability", follow=["AFFECTS"], statuses=ALL, count_by="related", sources=["nvd"])
    assert reach["counts"] == []                                            # the edges are CISA's
    with pytest.raises(query.QueryError):
        query.find(store, "vulnerability", statuses=ALL, sources=[])


def test_maturity_is_worked_out_never_declared(corpus):
    cat, store, raw, fixtures = corpus
    bare = {s["sector_id"]: s for s in status.report(cat, ADAPTERS, fixture_sources=fixtures)["sectors"]}
    assert len(bare) == 16
    # Without a raw store and an evidence store nothing past fixtures is claimed.
    assert {k: v["maturity"] for k, v in bare.items() if v["module"]} == {k: "M3" for k in MODULES}
    assert all(v["module"] for v in bare.values())                          # every sector has a module now
    assert [l["state"] for l in bare["it"]["levels"]] == ["met"] * 4 + ["not measured"] * 2 + ["not met"] * 2
    unmeasured = status.report(cat, ADAPTERS)["sectors"]
    assert {s["maturity"] for s in unmeasured if s["module"]} == {"M2"}       # no gold set: fixtures not measured either

    full = {s["sector_id"]: s for s in status.report(cat, ADAPTERS, fixture_sources=fixtures, raw=raw, store=store)["sectors"]}
    # On the synthetic corpus every module has data, so the software path reaches M5 and stops there.
    assert {k: v["maturity"] for k, v in full.items() if v["module"]} == {k: "M5" for k in MODULES}
    for v in full.values():
        assert [l["state"] for l in v["levels"]][6:] == ["not met", "not met"]          # M6 and M7: nobody can reach them yet
    assert "person other than the proposer" in full["it"]["levels"][6]["evidence"]
    caps = {c["capability"]: c["enabled"] for c in full["it"]["capabilities"]}
    assert caps == {"knowledge_graph": True, "regulatory": True, "cyber": True, "supply_chain": False,
                    "economic": False, "scientific": False, "systemic_risk": False, "agentic": False}
    assert not {c["capability"]: c["enabled"] for c in full["health"]["capabilities"]}["cyber"]
    mfg = {c["capability"]: c["enabled"] for c in full["crit-mfg"]["capabilities"]}
    assert mfg["economic"] and not mfg["cyber"]                                    # on only where the engine is consumed
    comms = {c["capability"]: c["enabled"] for c in full["comms"]["capabilities"]}
    assert comms["economic"] and not comms["cyber"]


def test_a_sector_with_no_module_claims_nothing_past_its_profile(corpus, monkeypatch, capsys):
    # Every sector has a module now, so the case is made by hiding one.
    cat, store, raw, fixtures = corpus
    real = modules.for_sector
    monkeypatch.setattr(modules, "for_sector", lambda sid: None if sid == "comms" else real(sid))
    bare = status.sector_status(cat, "comms", ADAPTERS, fixture_sources=fixtures)
    assert bare["maturity"] == "M0" and not bare["module"]
    assert [l["state"] for l in bare["levels"]] == ["met"] + ["not met"] * 7
    full = status.sector_status(cat, "comms", ADAPTERS, fixture_sources=fixtures, raw=raw, store=store)
    assert full["maturity"] == "M0"                                         # data held by an engine does not lift it
    assert not any(c["enabled"] for c in full["capabilities"] if c["capability"] != "regulatory")
    assert main(["status", "--all", "--gold", str(GOLD)]) == 0
    assert "no module; profile only" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["analytics", "comms"])


def test_a_level_cannot_be_skipped(corpus):
    cat, store, raw, fixtures = corpus
    # Data is held, but with no fixture evidence for the adapter the sector stays below M3.
    s = status.sector_status(cat, "it", ADAPTERS, fixture_sources=set(), raw=raw, store=store)
    assert s["maturity"] == "M2" and s["levels"][4]["state"] == "met"


def test_the_sector_matrix_document_is_what_the_code_says():
    cat = load_catalog()
    rep = status.report(cat, ADAPTERS, fixture_sources=status.fixture_sources(cat, evaluate.load_gold(GOLD)))
    doc = (ROOT / "docs" / "SECTOR_MATRIX.md").read_text()
    assert status.markdown(rep) in doc, "docs/SECTOR_MATRIX.md is stale: regenerate the table with `cii status --all --markdown`"


def test_endpoints_for_capabilities_health_and_analytics(corpus):
    cat, store, raw, fixtures = corpus
    ctx = api.Context(cat, store, raw=raw, fixture_sources=fixtures)
    def get(c, target):
        code, body = api.handle(c, "GET", target)
        return code, body.get("data") or body["error"]
    code, health = get(ctx, "/v2/health")
    assert code == 200 and health["status"] == "ok" and health["read_only"] and "loopback" in health["authentication"]
    code, caps = get(ctx, "/v2/capabilities")
    assert code == 200 and len(caps["sectors"]) == 16 and caps["measured_with"] == {"gold_set": True, "raw_store": True, "evidence_store": True}
    only_it = api.Context(cat, store, only=["it"], fixture_sources=fixtures)
    assert [s["sector_id"] for s in get(only_it, "/v2/capabilities")[1]["sectors"]] == ["it"]
    code, listed = get(ctx, "/v2/sectors/it/analytics")
    assert code == 200 and len(listed["items"]) == 8 and all(i["caveat"] for i in listed["items"])
    assert len(get(ctx, "/v2/sectors/comms/analytics")[1]["items"]) == 8
    code, ans = get(ctx, "/v2/sectors/it/analytics/exploited-by-vendor")
    assert code == 200 and ans["answer"]["matched"] == 0 and "does not mean none exist" in ans["answer"]["note"]
    assert get(ctx, "/v2/sectors/it/analytics/nope")[0] == 404
    assert get(only_it, "/v2/sectors/health/analytics")[0] == 404
    assert get(api.Context(cat), "/v2/sectors/it/analytics/exploited-by-vendor")[0] == 503


def test_a_sector_application_finds_only_within_its_own_sources(tmp_path):
    cat = load_catalog()
    store, _ = evaluate.build_corpus(evaluate.load_gold(GOLD), cat, ADAPTERS, tmp_path)
    for row in store.db.execute("SELECT assertion_id FROM assertion").fetchall():
        store.decide(row["assertion_id"], "reviewed", "test-reviewer")       # so the API has something to serve
    def matched(only, kind):
        return api.handle(api.Context(cat, store, only=only), "GET", f"/v2/find/{kind}")[1]["data"]["matched"]
    assert matched(None, "vulnerability") > 0 and matched(None, "recall") > 0
    assert matched(["health"], "recall") > 0 and matched(["health"], "vulnerability") == 0
    assert matched(["it"], "vulnerability") > 0 and matched(["it"], "recall") == 0
    code, body = api.handle(api.Context(cat, store), "GET", "/v2/sectors/it/analytics/exploited-by-vendor")
    counts = body["data"]["answer"]["counts"]
    assert code == 200 and counts and all(c["kind"] == "organization" for c in counts)


def test_status_and_analytics_commands(capsys, tmp_path, corpus):
    assert main(["status", "--all", "--gold", str(GOLD)]) == 0
    out = capsys.readouterr().out
    assert "it" in out and "M3" in out and "no module; profile only" not in out and "separate from target coverage" in out
    assert main(["status", "it", "--gold", str(GOLD), "--verbose"]) == 0
    assert "cyber=on" in capsys.readouterr().out
    assert main(["analytics", "it"]) == 0
    assert "exploited-by-weakness" in capsys.readouterr().out
    assert main(["analytics", "comms"]) == 0
    assert "telecommunications-statistics" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["analytics", "it", "exploited-by-vendor"])                    # needs a store

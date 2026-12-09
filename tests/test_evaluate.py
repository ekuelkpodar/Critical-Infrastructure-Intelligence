"""The evaluation harness: gold questions on the synthetic corpus, and the citation audit."""
import json
import os
from pathlib import Path

import pytest

from cii import evaluate, graph
from cii.adapters import ADAPTERS
from cii.catalog import load_catalog
from cii.cli import main

GOLD = Path(__file__).parent.parent / "eval" / "gold.yaml"


@pytest.fixture
def corpus(tmp_path):
    cat, gold = load_catalog(), evaluate.load_gold(GOLD)
    store, raw = evaluate.build_corpus(gold, cat, ADAPTERS, tmp_path)
    return cat, gold, store, raw


def prov(store, raw, **over):
    art = store.db.execute("SELECT artifact_id FROM assertion WHERE source_id = 'cisa-kev' LIMIT 1").fetchone()[0]
    base = dict(source_id="cisa-kev", artifact_id=art, observed_at="2026-01-01T00:00:00+00:00", jurisdiction="US",
                method="adapter:cisa_kev/1", created_by="test",
                evidence=json.dumps({"record_index": 0, "fragment": {"cveID": "CVE-1999-00001"}}))
    return {**base, **over}


def test_the_gold_set_passes_and_covers_every_module_and_both_kinds_of_answer(corpus):
    cat, gold, store, raw = corpus
    out = evaluate.run(gold, store, cat, raw, ADAPTERS)
    assert out["passed"] and out["corpus_is"] == "synthetic"
    assert out["accuracy"]["correct"] == out["accuracy"]["of"] >= 12
    assert out["abstention"]["abstained"] == out["abstention"]["of"] >= 10
    c = out["citations"]
    assert c["given"] == c["artifact_found_and_hash_verified"] == c["match_the_source_record"] == c["carry_the_answer"] > 0
    assert {q["entity"][1] for q in gold["questions"]} >= {"cve", "openfda-recall", "eia-plant", "epa-frs"}
    # Nothing is reviewed, so the default view must answer nothing at all.
    assert out["default_view"] == {"answers": 0, "resting_on_unreviewed_evidence": 0}


def test_asking_never_creates_an_entity(corpus):
    _, _, store, _ = corpus
    before = store.db.execute("SELECT COUNT(*) FROM entity").fetchone()[0]
    q = {"ask": "fact", "entity": ["vulnerability", "cve", "CVE-1999-99999"], "key": "listed_in_cisa_kev_on"}
    assert evaluate.answer(store, q, graph.STATUSES)["answer"] == "unknown"
    assert store.db.execute("SELECT COUNT(*) FROM entity").fetchone()[0] == before


def test_an_answer_where_none_is_due_fails_the_run_as_unsupported(corpus):
    cat, gold, store, raw = corpus
    vuln = store.mint_entity("vulnerability", "cve", "CVE-1999-00002")
    graph.propose_fact(store, vuln, "known_ransomware_campaign_use_as_reported", "Known", **prov(store, raw))
    out = evaluate.run(gold, store, cat, raw, ADAPTERS)
    row = next(r for r in out["rows"] if r["id"] == "kev-ransomware-2-absent")
    assert not out["passed"] and out["outcomes"]["unsupported"] == 1 and row["outcome"] == "unsupported"
    assert any("value not in the cited fragment" in p for p in row["citation_problems"])


def test_a_second_value_for_a_fact_is_reported_not_hidden(corpus):
    cat, gold, store, raw = corpus
    vuln = store.mint_entity("vulnerability", "cve", "CVE-1999-00001")
    graph.propose_fact(store, vuln, "cisa_due_date", "2030-01-01", **prov(store, raw))
    q = {"ask": "fact", "entity": ["vulnerability", "cve", "CVE-1999-00001"], "key": "cisa_due_date"}
    got = evaluate.answer(store, q, graph.STATUSES)["answer"]
    assert got == {"several": ["2026-01-22", "2030-01-01"]} and evaluate.outcome("2026-01-22", got) == "wrong"


def test_the_audit_catches_a_fragment_the_record_does_not_say_and_a_missing_artifact(corpus):
    cat, _, store, raw = corpus
    clean = evaluate.audit(store, cat, raw, ADAPTERS)
    assert clean["passed"] and clean["matches"] == clean["assertions"] > 50
    assert set(clean["by_source"]) == {"cisa-kev", "openfda", "eia", "epa-frs", "nvd", "epa-echo", "epa-sdwis", "fdic-bankfind", "cms-provider-data", "bts", "census-cbp", "fema", "nrc-adams", "usaspending", "gsa-buildings", "usace-nid", "fcc-opendata"}
    vuln = store.mint_entity("vulnerability", "cve", "CVE-1999-00001")
    lie = graph.propose_fact(store, vuln, "cisa_due_date", "2030-01-01", **prov(
        store, raw, evidence=json.dumps({"record_index": 0, "fragment": {"cveID": "CVE-1999-00001", "dueDate": "2030-01-01"}})))
    gone = graph.propose_fact(store, vuln, "note", "x", **prov(store, raw, artifact_id="0" * 64))
    quote = graph.propose_fact(store, vuln, "remark", "y", **prov(store, raw, evidence="a quoted sentence"))
    out = evaluate.audit(store, cat, raw, ADAPTERS)
    assert not out["passed"] and (out["mismatch"], out["unresolved"], out["not_checkable"]) == (1, 1, 1)
    assert {(e["assertion_id"], e["problem"]) for e in out["examples"]} == {(lie, "mismatch"), (gone, "unresolved")}
    assert quote not in {e["assertion_id"] for e in out["examples"]}


def test_a_damaged_artifact_is_not_accepted_as_a_citation(corpus):
    cat, _, store, raw = corpus
    sha = store.db.execute("SELECT artifact_id FROM assertion WHERE source_id = 'eia' LIMIT 1").fetchone()[0]
    path = raw._path(sha)
    os.chmod(path, 0o644)
    path.write_bytes(b"changed after the fact")
    out = evaluate.audit(store, cat, raw, ADAPTERS)
    assert not out["passed"] and out["by_source"]["eia"]["unresolved"] > 0 and out["by_source"]["cisa-kev"]["unresolved"] == 0


@pytest.mark.parametrize("text", [
    "schema: other/1\nquestions: []\n",
    "schema: cii.eval/1\nquestions:\n  - {id: a, ask: fact, entity: [x, y, z], key: k, expect: 1}\n  - {id: a, ask: fact, entity: [x, y, z], key: k, expect: 1}\n",
    "schema: cii.eval/1\nquestions:\n  - {id: a, ask: guess, entity: [x, y, z], expect: 1}\n",
    "schema: cii.eval/1\nquestions:\n  - {id: a, ask: fact, entity: [x, y, z], key: k}\n",          # no expectation
])
def test_a_malformed_gold_set_is_refused(tmp_path, text):
    path = tmp_path / "gold.yaml"
    path.write_text(text)
    with pytest.raises(evaluate.GoldError):
        evaluate.load_gold(path)


def test_the_command_exits_zero_only_when_everything_passes(capsys, tmp_path):
    assert main(["evaluate", "--gold", str(GOLD)]) == 0
    assert "PASS" in capsys.readouterr().out
    bad = tmp_path / "eval" / "gold.yaml"
    bad.parent.mkdir()
    (tmp_path / "tests").symlink_to(GOLD.parent.parent / "tests")
    bad.write_text(GOLD.read_text().replace('expect: "2026-01-01"', 'expect: "2026-01-09"'))
    assert main(["evaluate", "--gold", str(bad)]) == 1
    assert "kev-listed-1: wrong" in capsys.readouterr().out

"""Evaluation: does the platform answer from evidence, and say "unknown" when it has none?

Two checks, neither of which uses a network.

``run``    scores a gold set of questions whose answers are known. The only gold set today
           is built on synthetic fixtures (eval/gold.yaml), so its answers are known because
           the fixtures were written by hand. It is NOT a reviewed gold set over real data:
           that needs a reviewer, and there is none. It guards against regressions.
``audit``  takes any evidence store and re-checks every assertion's citation against the raw
           artifact it names. It says whether what was written matches what was fetched; it
           says nothing about whether the source itself is right.

Every question is asked twice: in the default view (reviewed or approved evidence only) and
in the candidate view. An answer in the default view that rests on an unreviewed assertion
is a leak.
"""
from __future__ import annotations

import json
import urllib.parse
from pathlib import Path

import yaml

from . import datasets, graph, modules
from .collect import Collector, Response, normalized
from .raw import RawStore, RawStoreError
from .store import EvidenceStore

SCHEMA = "cii.eval/1"
UNKNOWN = "unknown"
OUTCOMES = ("correct", "wrong", "missed", "abstained", "unsupported")
REVIEWED = ("reviewed", "approved")


class GoldError(ValueError):
    pass


# -- the corpus a gold set is asked against --------------------------------------------------
class _Files:
    """Serves fixture files in place of the network: one file per target, or one member per URL."""

    def __init__(self, by_host: dict):
        self.by_host = by_host

    def get(self, url, hosts, max_bytes, headers=None):
        host = url.split("/")[2]
        path, split = self.by_host[host]
        body = Path(path).read_bytes()
        if split is True:  # the fixture is one JSON object keyed by a segment of the URL's path
            doc = json.loads(body)
            (member,) = [k for k in doc if k in url.split("?")[0].split("/")]
            body = json.dumps(doc[member]).encode()
        elif split:        # ... or keyed by the value of one query parameter (a page offset, say)
            value = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query, keep_blank_values=True)[split][0]
            body = json.dumps(json.loads(body)[value]).encode()
        return Response(200, body, url)

    def post(self, url, hosts, max_bytes, body, headers=None):
        """A request with a body is answered by the fixture member named by one field of that body (a page, say)."""
        path, split = self.by_host[url.split("/")[2]]
        return Response(200, json.dumps(json.loads(Path(path).read_bytes())[str(json.loads(body)[split])]).encode(), url)


def load_gold(path) -> dict:
    gold = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(gold, dict) or gold.get("schema") != SCHEMA:
        raise GoldError(f"{path}: not a {SCHEMA} gold set")
    ids = [q.get("id") for q in gold.get("questions") or []]
    if not ids or None in ids or len(set(ids)) != len(ids):
        raise GoldError(f"{path}: questions need unique ids")
    for q in gold["questions"]:
        if q.get("ask") not in ("fact", "edge") or "expect" not in q or len(q.get("entity") or ()) != 3:
            raise GoldError(f"{path}: question {q['id']} needs ask (fact|edge), entity [kind, namespace, id] and expect")
        if q["ask"] == "fact" and not q.get("key") or q["ask"] == "edge" and not q.get("predicate"):
            raise GoldError(f"{path}: question {q['id']} needs a key (fact) or a predicate (edge)")
    gold["_dir"] = Path(path).resolve().parent
    return gold


def build_corpus(gold: dict, catalog, adapters, root) -> tuple[EvidenceStore, RawStore]:
    """Fetch the gold set's fixture files through the real collector and load them. No network."""
    raw, store = RawStore(Path(root) / "raw"), EvidenceStore()
    for item in gold.get("corpus") or []:
        target = catalog.targets[item["target_id"]]
        source = catalog.sources[target.source_id]
        adapter = adapters[target.source_id]
        files = _Files({h: (gold["_dir"] / item["file"], item.get("split_by_query") or item.get("split_by_body") or bool(item.get("split_by_path"))) for h in source.hosts})
        env = {adapter.key_env: "synthetic-key"} if getattr(adapter, "key_env", None) else {}
        result = Collector(catalog, raw, files, adapters, live=True, env=env,
                           sleep=lambda seconds: None).collect(item["target_id"])
        if result["state"] != "complete":
            raise GoldError(f"corpus: {item['target_id']} did not load: {result['reason']}")
        datasets.load(store, catalog, raw, adapters, item["target_id"], created_by="evaluation-corpus")
    return store, raw


# -- answering -----------------------------------------------------------------------------
def _entity(store, ref) -> str | None:
    kind, namespace, external_id = (str(x) for x in ref)
    row = store.db.execute("SELECT entity_id FROM entity WHERE kind = ? AND namespace = ? AND external_id = ?",
                           (kind, namespace, external_id)).fetchone()
    return row["entity_id"] if row else None          # looked up, never minted: asking must not create


def _name(store, node: str):
    ent = store.entity(node) if node.startswith("ent-") else None
    return [ent["kind"], ent["namespace"], ent["external_id"]] if ent else node


def answer(store, question: dict, statuses=REVIEWED) -> dict:
    """What the store says, with the assertions it rests on; "unknown" when it says nothing."""
    eid = _entity(store, question["entity"])
    if eid is None:
        return {"answer": UNKNOWN, "citations": [], "why": "no such entity"}
    marks = ",".join("?" * len(statuses))
    if question["ask"] == "fact":
        rows = store.db.execute(
            f"SELECT a.*, s.status FROM assertion a JOIN assertion_status s USING (assertion_id) WHERE a.kind = 'fact' "
            f"AND a.subject = ? AND a.predicate = ? AND s.status IN ({marks}) ORDER BY a.assertion_id",
            (eid, question["key"], *statuses)).fetchall()
        values = sorted({r["object"] for r in rows})
        found = [json.loads(v) for v in values]
        cites = [dict(r) for r in rows]
    else:
        inward = question.get("direction") == "in"
        edges = [e for e in graph.neighborhood(store, eid, statuses=tuple(statuses))["edges"]
                 if e["predicate"] == question["predicate"] and e["object" if inward else "subject"] == eid]
        found = sorted((_name(store, e["subject" if inward else "object"]) for e in edges), key=json.dumps)
        cites = edges
    if not found:
        return {"answer": UNKNOWN, "citations": [], "why": "nothing on record in this view"}
    value = found if question["ask"] == "edge" else (found[0] if len(found) == 1 else {"several": found})
    return {"answer": value, "citations": [
        {"assertion_id": c["assertion_id"], "status": c["status"], "artifact_id": c["artifact_id"],
         "evidence": c["evidence"], "method": c["method"]} for c in cites]}


def outcome(expected, got) -> str:
    if expected == UNKNOWN:
        return "abstained" if got == UNKNOWN else "unsupported"
    if got == UNKNOWN:
        return "missed"
    if isinstance(expected, list):
        expected = sorted(expected, key=json.dumps)
    if isinstance(expected, dict) and isinstance(expected.get("several"), list):
        expected = {"several": sorted(expected["several"], key=json.dumps)}
    if isinstance(got, dict) and "several" in got:
        got = {"several": sorted(got["several"], key=json.dumps)}
    return "correct" if got == expected else "wrong"


# -- citations -----------------------------------------------------------------------------
class _Citations:
    """Re-reads artifacts to check that an assertion says what its record says."""

    def __init__(self, catalog, raw, adapters):
        self.catalog, self.raw, self.adapters = catalog, raw, adapters
        self.ok: dict[str, bool] = {}
        self.runs: dict[str, tuple] = {}              # artifact -> (target_id, adapter tag, artifacts of its run)
        by_run: dict[tuple, dict] = {}
        for r in raw.records():
            if r.get("ok"):
                by_run.setdefault((r["job_key"], r.get("run", 0)), {})[r["url"]] = r
        for (_, _), by_url in by_run.items():
            first = next(iter(by_url.values()))
            target = catalog.targets.get(first["target_id"])
            adapter = adapters.get(first["source_id"])
            if target is None or adapter is None:
                continue
            urls = adapter.requests(target)
            if not all(u in by_url for u in urls):
                continue
            shas = [by_url[u]["sha256"] for u in urls]
            for s in shas:
                self.runs.setdefault(s, (target.target_id, f"adapter:{adapter.name}/{adapter.version}", tuple(shas)))
        self._records: dict[tuple, list] = {}

    def resolves(self, artifact: str) -> bool:
        if artifact not in self.ok:
            try:
                self.raw.get(artifact)
                self.ok[artifact] = True
            except (FileNotFoundError, RawStoreError):
                self.ok[artifact] = False
        return self.ok[artifact]

    def check(self, cite: dict) -> str:
        """'matches', 'mismatch', 'unresolved' (no such artifact), or 'not_checkable' with the record."""
        if not self.resolves(cite["artifact_id"]):
            return "unresolved"
        run = self.runs.get(cite["artifact_id"])
        try:
            ev = json.loads(cite["evidence"])
            index, fragment = ev["record_index"], ev["fragment"]
        except (ValueError, KeyError, TypeError):
            return "not_checkable"                    # evidence in another shape (e.g. a quote)
        if run is None or run[1] != cite["method"] or not isinstance(fragment, dict):
            return "not_checkable"                    # the adapter that read it has changed since
        target_id, _, shas = run
        if shas not in self._records:
            target = self.catalog.targets[target_id]
            self._records[shas] = normalized(self.adapters[target.source_id], target, self.raw, list(shas))
        # A record's index counts within its own artifact, so find the record through the binding
        # that says which artifact a record came from.
        bind = modules.binding(self.catalog.targets[target_id].source_id, self.catalog.targets[target_id].locator)
        mine = [r for r in self._records[shas] if r.get("record_index") == index
                and shas[bind.artifact_index(r) if bind and len(shas) > 1 else 0] == cite["artifact_id"]]
        if len(mine) != 1:
            return "mismatch"
        record = mine[0]
        def says(key) -> bool:
            have, cited = record[key], fragment[key]
            # A record may list several entries under one field; citing one of them is citing the record.
            return have == cited or (isinstance(have, list) and not isinstance(cited, list) and cited in have)
        return "matches" if all(says(k) for k in fragment if k in record) else "mismatch"


def _supports(question: dict, got, cite: dict) -> bool:
    """A fact's cited fragment must carry the value given as the answer."""
    if question["ask"] != "fact":
        return True
    try:
        fragment = json.loads(cite["evidence"])["fragment"]
    except (ValueError, KeyError, TypeError):
        return False
    wanted = got["several"] if isinstance(got, dict) and "several" in got else [got]
    carried = list(fragment.values()) if isinstance(fragment, dict) else []
    def inside(v):
        return v in carried or (isinstance(v, dict) and all(x in carried for x in v.values()))
    return any(inside(v) for v in wanted)


# -- the two reports -------------------------------------------------------------------------
def run(gold: dict, store, catalog, raw, adapters) -> dict:
    cites = _Citations(catalog, raw, adapters)
    counts = {o: 0 for o in OUTCOMES}
    leaks = cited = resolved = matched = supported = default_answers = 0
    rows = []
    for q in gold["questions"]:
        strict, loose = answer(store, q), answer(store, q, graph.STATUSES)
        result = outcome(q["expect"], loose["answer"])
        counts[result] += 1
        default_answers += strict["answer"] != UNKNOWN
        leaks += sum(c["status"] not in REVIEWED for c in strict["citations"])
        problems = []
        for c in loose["citations"]:
            cited += 1
            state = cites.check(c)
            resolved += state != "unresolved"
            matched += state == "matches"
            ok = _supports(q, loose["answer"], c)
            supported += ok
            if state != "matches" or not ok:
                problems.append(f"{c['assertion_id']}: record {state}" + ("" if ok else "; value not in the cited fragment"))
        rows.append({"id": q["id"], "expected": q["expect"], "answer": loose["answer"], "outcome": result,
                     "default_view_answer": strict["answer"], "citations": len(loose["citations"]),
                     "citation_problems": problems})
    answerable = counts["correct"] + counts["wrong"] + counts["missed"]
    unanswerable = counts["abstained"] + counts["unsupported"]
    passed = (counts["wrong"] == counts["missed"] == counts["unsupported"] == leaks == 0
              and cited == resolved == matched == supported)
    return {"schema": SCHEMA, "gold": gold.get("title", ""), "corpus_is": gold.get("corpus_is", "unstated"),
            "questions": len(rows), "outcomes": counts,
            "accuracy": {"correct": counts["correct"], "of": answerable},
            "abstention": {"abstained": counts["abstained"], "of": unanswerable},
            "citations": {"given": cited, "artifact_found_and_hash_verified": resolved,
                          "match_the_source_record": matched, "carry_the_answer": supported},
            "default_view": {"answers": default_answers, "resting_on_unreviewed_evidence": leaks},
            "passed": passed, "rows": rows,
            "note": "Answers in this gold set are known because its corpus is hand-written synthetic data. "
                    "It is a regression check, not a reviewed benchmark over real data."}


def audit(store, catalog, raw, adapters, examples: int = 10) -> dict:
    """Re-check every dataset assertion in a store against the artifact it cites."""
    cites = _Citations(catalog, raw, adapters)
    counts = {"matches": 0, "mismatch": 0, "unresolved": 0, "not_checkable": 0}
    by_source: dict[str, dict] = {}
    bad = []
    for r in store.db.execute("SELECT assertion_id, source_id, artifact_id, evidence, method FROM assertion "
                              "ORDER BY assertion_id"):
        state = cites.check(dict(r))
        counts[state] += 1
        per = by_source.setdefault(r["source_id"], {k: 0 for k in counts})
        per[state] += 1
        if state in ("mismatch", "unresolved") and len(bad) < examples:
            bad.append({"assertion_id": r["assertion_id"], "source_id": r["source_id"], "problem": state})
    total = sum(counts.values())
    return {"schema": SCHEMA, "assertions": total, **counts, "by_source": by_source, "examples": bad,
            "passed": counts["mismatch"] == counts["unresolved"] == 0,
            "note": "'matches' means the assertion repeats what the fetched record says, and the artifact's hash "
                    "still verifies. It does not mean the source is right, and it is not a review. 'not_checkable' "
                    "means the evidence is not a dataset record, or the adapter has changed since it was read."}

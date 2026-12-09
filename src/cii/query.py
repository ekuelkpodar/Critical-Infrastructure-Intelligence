"""Find entities by what the evidence says about them, with the assertions each answer rests on.

    find(store, "vulnerability", ["nvd_cvss_as_published.baseSeverity=CRITICAL"],
         follow=["AFFECTS", "PRODUCED_BY"], count_by="related")

A condition names a fact, optionally a field inside its value, an operator and a value.
Conditions on the same fact must all hold for one and the same recorded value, so
"version=3.1" and "baseSeverity=CRITICAL" cannot be satisfied by two different scores.

By default only reviewed or approved evidence is searched, so with nothing reviewed the
answer is empty, not "none exist". Candidates can be included and stay labelled.

A result is what sources say. It is never a statement that a rule applies to anyone, and a
count is a count of records held, which may be a sample.
"""
from __future__ import annotations

import json
import re
from collections import Counter

from .graph import STATUSES, GraphError
from .ontology import ACTIVE
from .store import EvidenceStore

REVIEWED = ("reviewed", "approved")
MAX_LIMIT, MAX_MATCHES, MAX_FOLLOW = 500, 20000, 4
OPS = ("!=", ">=", "<=", "^=", "~=", "=", ">", "<")      # longest first, so ">=" is not read as ">"
_COND = re.compile(r"^\s*([A-Za-z_][\w-]*)((?:\.[\w-]+)*)\s*(" + "|".join(re.escape(o) for o in OPS) + r")\s*(.*?)\s*$")
_STEP = re.compile(r"^(~?)([A-Z_]+)$")


class QueryError(ValueError):
    pass


def parse_condition(text: str) -> tuple:
    """'fact_key.field>=9' -> (fact key, path inside the value, operator, value)."""
    m = _COND.match(text or "")
    if not m:
        raise QueryError(f"cannot read condition {text!r}; expected fact[.field] then one of {' '.join(OPS)} then a value")
    key, path, op, value = m.groups()
    return key, tuple(p for p in path.split(".") if p), op, value


def _dig(value, path):
    for p in path:
        if not isinstance(value, dict) or p not in value:
            return None
        value = value[p]
    return value


def _number(x):
    if isinstance(x, bool):
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _holds(have, op: str, want: str) -> bool:
    if have is None or isinstance(have, (dict, list)):
        return False                                    # nothing recorded there: never a match, for any operator
    if op in (">=", "<=", ">", "<"):
        a, b = _number(have), _number(want)
        if a is None or b is None:
            return False                                # not a number: not compared, never guessed
        return {">=": a >= b, "<=": a <= b, ">": a > b, "<": a < b}[op]
    text = str(have)
    a, b = _number(have), _number(want)
    same = text == want or (a is not None and b is not None and a == b)
    return {"=": same, "!=": not same, "^=": text.startswith(want), "~=": want.lower() in text.lower()}[op]


def _step(text: str) -> tuple[bool, str]:
    m = _STEP.match(text or "")
    if not m or m.group(2) not in ACTIVE.predicates:
        raise QueryError(f"unknown step {text!r}; use a predicate name, with ~ in front to walk it backwards")
    return bool(m.group(1)), m.group(2)


def _describe(store: EvidenceStore, node: str) -> dict:
    ent = store.entity(node) if node.startswith("ent-") else None
    if ent:
        return {"id": node, "kind": ent["kind"], "external_id": f"{ent['namespace']}:{ent['external_id']}",
                "label": ent["label"]}
    kind, _, value = node.partition(":")
    return {"id": node, "kind": kind, "external_id": None, "label": value}


def find(store: EvidenceStore, kind: str, where=(), follow=(), statuses=REVIEWED, limit: int = 50,
         count_by: str | None = None, sources=None) -> dict:
    """`sources`, when given, limits the search to evidence from those sources: a sector's own view."""
    from . import modules
    modules.load_all()
    if kind not in ACTIVE.kinds:
        raise QueryError(f"unknown kind {kind!r}; known: {', '.join(sorted(ACTIVE.kinds))}")
    if set(statuses) - set(STATUSES) or not statuses:
        raise QueryError("unknown status")
    if not 1 <= limit <= MAX_LIMIT:
        raise QueryError(f"limit must be 1..{MAX_LIMIT}")
    conditions = [parse_condition(c) if isinstance(c, str) else tuple(c) for c in where]
    steps = [_step(s) for s in follow]
    if len(steps) > MAX_FOLLOW:
        raise QueryError(f"at most {MAX_FOLLOW} steps may be followed")
    if count_by and count_by != "related":
        count_key, count_path = parse_condition(count_by + "=x")[:2]
    elif count_by and not steps:
        raise QueryError("count_by 'related' needs something to follow")
    marks = ",".join("?" * len(statuses))
    if sources is not None:
        sources = sorted(set(sources))
        if not sources:
            raise QueryError("no source is in scope")
    only = f" AND a.source_id IN ({','.join('?' * len(sources))})" if sources is not None else ""
    src = tuple(sources or ())

    # 1. Which entities have, for every fact named, one recorded value meeting all its conditions.
    by_key: dict[str, list] = {}
    for key, path, op, value in conditions:
        by_key.setdefault(key, []).append((path, op, value))
    matched: dict[str, list] | None = None             # entity -> the facts that matched
    for key, tests in by_key.items():
        rows = store.db.execute(
            f"SELECT a.assertion_id, a.subject, a.object, a.source_id, a.artifact_id, s.status FROM assertion a "
            f"JOIN assertion_status s USING (assertion_id) JOIN entity e ON e.entity_id = a.subject "
            f"WHERE a.kind = 'fact' AND a.predicate = ? AND e.kind = ? AND s.status IN ({marks}){only} "
            f"ORDER BY a.subject, a.assertion_id", (key, kind, *statuses, *src))
        hits: dict[str, list] = {}
        for r in rows:
            value = json.loads(r["object"])
            if all(_holds(_dig(value, path), op, want) for path, op, want in tests):
                hits.setdefault(r["subject"], []).append(
                    {"fact": key, "value": value, "assertion_id": r["assertion_id"], "status": r["status"],
                     "source_id": r["source_id"], "artifact_id": r["artifact_id"]})
        matched = hits if matched is None else {e: matched[e] + f for e, f in hits.items() if e in matched}
    if matched is None:                                 # no condition: every entity of the kind with any evidence in view
        rows = store.db.execute(
            f"SELECT DISTINCT e.entity_id FROM entity e JOIN assertion a ON a.subject = e.entity_id OR a.object = e.entity_id "
            f"JOIN assertion_status s USING (assertion_id) WHERE e.kind = ? AND s.status IN ({marks}){only}", (kind, *statuses, *src))
        matched = {r["entity_id"]: [] for r in rows}
    ids = sorted(matched)
    if len(ids) > MAX_MATCHES:
        raise QueryError(f"more than {MAX_MATCHES} entities match; add a condition")

    # 2. Walk the steps asked for from every match, keeping the edges walked.
    related: dict[str, dict[str, list]] = {e: {e: []} for e in ids}     # start -> node reached -> edges on the way
    for backwards, predicate in steps:
        here, there = ("object", "subject") if backwards else ("subject", "object")
        frontier = sorted({n for reach in related.values() for n in reach})
        hops: dict[str, list] = {}
        for i in range(0, len(frontier), 500):
            chunk = frontier[i:i + 500]
            rows = store.db.execute(
                f"SELECT a.assertion_id, a.subject, a.object, s.status FROM assertion a JOIN assertion_status s "
                f"USING (assertion_id) WHERE a.kind = 'edge' AND a.predicate = ? AND s.status IN ({marks}){only} "
                f"AND a.{here} IN ({','.join('?' * len(chunk))}) ORDER BY a.assertion_id",
                (predicate, *statuses, *src, *chunk))
            for r in rows:
                hops.setdefault(r[here], []).append((r[there], r["assertion_id"]))
        related = {start: {nxt: path + [aid] for node, path in reach.items() for nxt, aid in hops.get(node, ())}
                   for start, reach in related.items()}

    # 3. Count over every match, then describe the first `limit`.
    counts = None
    if count_by == "related":
        tally = Counter(n for reach in related.values() for n in reach)
        counts = [{**_describe(store, n), "entities": c} for n, c in tally.most_common(MAX_LIMIT)]
    elif count_by:
        tally, without = Counter(), 0
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            rows = store.db.execute(
                f"SELECT a.subject, a.object FROM assertion a JOIN assertion_status s USING (assertion_id) "
                f"WHERE a.kind = 'fact' AND a.predicate = ? AND s.status IN ({marks}){only} "
                f"AND a.subject IN ({','.join('?' * len(chunk))})", (count_key, *statuses, *src, *chunk))
            seen: dict[str, set] = {}
            for r in rows:
                v = _dig(json.loads(r["object"]), count_path)
                if v is not None and not isinstance(v, (dict, list)):
                    seen.setdefault(r["subject"], set()).add(str(v))
            for e in chunk:
                tally.update(seen.get(e, ()))
                without += e not in seen
        counts = [{"value": v, "entities": c} for v, c in sorted(tally.items(), key=lambda x: (-x[1], x[0]))[:MAX_LIMIT]]
        if without:
            counts.append({"value": None, "entities": without, "meaning": "nothing recorded; not the same as none"})
    results = []
    for e in ids[:limit]:
        row = {"entity": _describe(store, e), "matched": matched[e]}
        if steps:
            row["related"] = [{**_describe(store, n), "via": path} for n, path in sorted(related[e].items())]
        results.append(row)
    unreviewed = any(s not in REVIEWED for s in statuses)
    return {
        "kind": kind, "where": [f"{k}{''.join('.' + p for p in path)}{op}{v}" for k, path, op, v in conditions],
        "follow": [("~" if b else "") + p for b, p in steps], "statuses": list(statuses),
        "sources": sources,
        "matched": len(ids), "returned": len(results), "truncated": len(ids) > len(results),
        "count_by": count_by, "counts": counts, "results": results,
        "note": ("Includes unreviewed candidates: nothing here has been checked by a person. " if unreviewed else
                 "Only reviewed or approved evidence was searched; an empty answer does not mean none exist. ")
                + "Results are what sources say about the records held, which may be samples. "
                  "Nothing here states that a rule applies to anyone.",
    }


__all__ = ["find", "parse_condition", "QueryError", "GraphError"]

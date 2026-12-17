"""Held dataset copies -> entities and candidate assertions, and what is new in them.

Nothing here uses the network: it reads the latest complete run in the raw
store. Everything written is a *candidate* citing the raw artifact it came
from. No link to a legal provision is created, and names are not matched
across sources: a vendor or firm is identified only by the source's own
spelling, inside that source's namespace.

How a source's records are identified, dated and turned into assertions is
owned by one module (cii.modules.DatasetBinding); this file is the shared
machinery around those bindings.
"""
from __future__ import annotations

import hashlib
import json
import re

from . import graph, modules
from .planner import canonical_json

MAX_LISTED = 200
# Fields an adapter adds about the response, not about the record.
BOOKKEEPING = ("record_index", "source_total", "source_last_updated", "catalog_version", "truncated", "route", "page",
               "window_from", "window_to")
_YMD = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
_PERIOD = re.compile(r"^(\d{4})(?:-(\d{2}))?$")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
def held_copy(catalog, raw, adapters, target_id: str, back: int = 0) -> dict | None:
    """The latest complete run held for a target (back=1: the one before), or None. No network."""
    target = catalog.targets.get(target_id)
    adapter = adapters.get(target.source_id) if target else None
    if adapter is None:
        return None
    from .collect import Collector, normalized
    key = Collector(catalog, raw, None, adapters).job_key(target, adapter)
    urls = adapter.requests(target)
    runs: dict[int, dict] = {}
    for r in raw.records():
        if r.get("job_key") == key and r.get("ok"):
            runs.setdefault(r.get("run", 0), {})[r["url"]] = r
    complete = sorted(n for n, by_url in runs.items() if all(u in by_url for u in urls))
    if len(complete) <= back:
        return None
    n = complete[-1 - back]
    shas = [runs[n][u]["sha256"] for u in urls]
    return {"target_id": target_id, "source_id": target.source_id, "run": n,
            "retrieved_at": max(runs[n][u]["retrieved_at"] for u in urls), "artifacts": shas,
            "adapter": f"{adapter.name}/{adapter.version}",
            "records": normalized(adapter, target, raw, shas)}


def iso(value) -> str | None:
    """A source date or reporting period as YYYY-MM-DD, or None when it is not one."""
    if not isinstance(value, str):
        return None
    if _ISO.match(value):
        return value
    if _STAMP.match(value):    # a timestamp is dated by its day, as written by the source
        return value[:10]
    m = _YMD.match(value)
    if m:
        return "-".join(m.groups())
    m = _PERIOD.match(value)   # a reporting period (year or month) is dated by its first day
    return f"{m.group(1)}-{m.group(2) or '01'}-01" if m else None


def load(store, catalog, raw, adapters, target_id: str, *, created_by: str) -> dict:
    """Write the latest held copy of a target as entities and candidate assertions. Idempotent.

    A record already loaded with the same content is skipped, so it keeps citing
    the artifact it was first seen in; a record whose content changed is proposed
    again beside the earlier assertions, which are never altered.
    """
    copy = held_copy(catalog, raw, adapters, target_id)
    if copy is None:
        raise LookupError(f"no complete copy of {target_id} is held; run collect first")
    bind = modules.binding(copy["source_id"], catalog.targets[target_id].locator)
    if bind is None:
        raise LookupError(f"no module binds source {copy['source_id']}")
    made, entities, skipped = set(), set(), 0

    def mint(kind, namespace, external_id, label=""):
        eid = store.mint_entity(kind, namespace, external_id, label)
        entities.add(eid)
        return eid

    for rec in copy["records"]:
        content = {k: v for k, v in rec.items() if k not in (*BOOKKEEPING, *bind.not_compared)}
        digest = hashlib.sha256(canonical_json(content).encode()).hexdigest()
        art = copy["artifacts"][bind.artifact_index(rec) if len(copy["artifacts"]) > 1 else 0]
        base = dict(source_id=copy["source_id"], jurisdiction="US", method=f"adapter:{copy['adapter']}",
                    created_by=created_by)

        def prov(fragment, valid_from=None):
            return dict(base, artifact_id=art, observed_at=copy["retrieved_at"], valid_from=valid_from,
                        evidence=canonical_json({"record_index": rec["record_index"], "fragment": fragment}))

        def edge(s, p, o, fragment, valid_from=None):
            made.add(graph.propose_edge(store, s, p, o, **prov(fragment, valid_from)))

        def fact(entity, key, value, fragment, valid_from=None):
            made.add(graph.propose_fact(store, entity, key, value, **prov(fragment, valid_from)))

        subject = mint(*bind.subject(rec))
        seen = store.db.execute(
            "SELECT 1 FROM assertion WHERE kind = 'fact' AND subject = ? AND predicate = 'source_record_sha256' "
            "AND object = ? AND source_id = ? LIMIT 1", (subject, json.dumps(digest), copy["source_id"])).fetchone()
        if seen:
            skipped += 1
            continue
        bind.load(rec, mint, edge, fact)
        fact(subject, "source_record_sha256", digest, {"record_sha256": digest})
    return {"target_id": target_id, "run": copy["run"], "retrieved_at": copy["retrieved_at"],
            "records": len(copy["records"]), "records_unchanged_and_skipped": skipped,
            "entities_touched": len(entities), "assertions_proposed": len(made), "status": "candidate",
            "note": "Nothing loaded here is reviewed. Names are the source's own and are not matched across sources."}



def changes(catalog, raw, adapters, since: str, until: str | None, sector_ids: list[str]) -> dict:
    """Records in the held copies whose source date falls in the window, per dataset target."""
    scope: dict[str, set] = {}
    for sid in sector_ids:
        for link in catalog.profiles[sid].targets:
            if catalog.targets[link.target_id].kind == "dataset":
                scope.setdefault(link.target_id, set()).add(sid)
    out, not_held = [], []
    for tid in sorted(scope):
        bind = modules.binding(catalog.targets[tid].source_id, catalog.targets[tid].locator)
        copy = held_copy(catalog, raw, adapters, tid) if bind else None
        if copy is None:
            not_held.append(tid)
            continue
        items, undated = [], 0
        for rec in copy["records"]:
            d = bind.date_of(rec) if bind.date_of else iso(rec.get(bind.date_field))
            if d is None:
                undated += 1
            elif d >= since and not (until and d > until):
                items.append({"id": bind.record_id(rec), "date": d, **{k: rec[k] for k in bind.show if k in rec}})
        items.sort(key=lambda i: (i["date"], i["id"]), reverse=True)
        before = held_copy(catalog, raw, adapters, tid, back=1)
        new_ids = compared = None
        if before is not None:
            def content(r):
                return {k: v for k, v in r.items() if k not in (*BOOKKEEPING, *bind.not_compared)}
            old = {bind.record_id(r): content(r) for r in before["records"]}
            new = {bind.record_id(r): content(r) for r in copy["records"]}
            new_ids = sorted(i for i in new if i not in old)
            gone = sorted(i for i in old if i not in new)
            changed = sorted((i, sorted(k for k in {*old[i], *new[i]} if old[i].get(k) != new[i].get(k)))
                             for i in new if i in old and old[i] != new[i])
            compared = {
                "previous_retrieved_at": before["retrieved_at"],
                "added": {"count": len(new_ids), "ids": new_ids[:MAX_LISTED]},
                "no_longer_listed": {"count": len(gone), "ids": gone[:MAX_LISTED]},
                "changed": {"count": len(changed),
                            "items": [{"id": i, "fields": f} for i, f in changed[:MAX_LISTED]]},
                "unchanged": len(new) - len(new_ids) - len(changed),
                "note": "A comparison of two fetched copies. A record no longer listed has left the copy we "
                        "fetch; that is not a finding that anything closed, ended or was resolved.",
            }
        out.append({
            "target_id": tid, "source_id": copy["source_id"], "label": catalog.targets[tid].label,
            "sectors": sorted(scope[tid]), "retrieved_at": copy["retrieved_at"], "run": copy["run"],
            "artifacts_sha256": copy["artifacts"], "records_held": len(copy["records"]),
            "date_field": bind.date_field, "date_means": bind.date_means,
            "records_in_window": len(items), "records_without_a_usable_date": undated,
            "items": items[:MAX_LISTED], "items_truncated": len(items) > MAX_LISTED,
            "not_in_the_previous_fetch": None if new_ids is None else {
                "previous_retrieved_at": before["retrieved_at"], "count": len(new_ids), "ids": new_ids[:MAX_LISTED]},
            # None: only one copy is held (or the earlier one was read by an older adapter), so nothing
            # was compared. That is not "no change".
            "compared_with_the_previous_fetch": compared,
            "caveat": bind.caveat, "review_status": "unreviewed",
        })
    return {"targets": out, "not_held": not_held}

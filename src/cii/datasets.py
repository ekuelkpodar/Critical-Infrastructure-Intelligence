"""Held dataset copies -> entities and candidate assertions, and what is new in them.

Nothing here uses the network: it reads the latest complete run in the raw
store. Everything written is a *candidate* citing the raw artifact it came
from. No link to a legal provision is created, and names are not matched
across sources: a vendor or firm is identified only by the source's own
spelling, inside that source's namespace.

openFDA's own caution is honoured: recall status and termination are not
loaded or compared, so this cannot be used to follow a recall's lifecycle,
and nothing here is an alert.
"""
from __future__ import annotations

import hashlib
import json
import re

from . import graph
from .planner import canonical_json

MAX_LISTED = 200
_YMD = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Fields that would track a recall's lifecycle; see the module note.
OPENFDA_LIFECYCLE = ("status", "termination_date")


def held_copy(catalog, raw, adapters, target_id: str, back: int = 0) -> dict | None:
    """The latest complete run held for a target (back=1: the one before), or None. No network."""
    target = catalog.targets.get(target_id)
    adapter = adapters.get(target.source_id) if target else None
    if adapter is None:
        return None
    from .collect import Collector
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
            "records": adapter.normalize(target, [raw.get(s) for s in shas])}


def iso(value) -> str | None:
    """A source date as YYYY-MM-DD, or None when it is not one."""
    if not isinstance(value, str):
        return None
    if _ISO.match(value):
        return value
    m = _YMD.match(value)
    return "-".join(m.groups()) if m else None


def _kev_id(rec) -> str:
    return rec["cveID"]


def _recall_id(rec) -> str:
    if rec.get("recall_number"):
        return rec["recall_number"]
    stable = {k: v for k, v in rec.items() if k not in ("record_index", "source_last_updated", "source_total",
                                                        *OPENFDA_LIFECYCLE)}
    return f"{rec['category']}/event-{rec['event_id']}/{hashlib.sha256(canonical_json(stable).encode()).hexdigest()[:12]}"


# source -> how its records are identified, dated and summarised
SOURCES = {
    "cisa-kev": {"id": _kev_id, "date_field": "dateAdded", "show": ("vendorProject", "product", "vulnerabilityName",
                                                                    "dueDate", "knownRansomwareCampaignUse"),
                 "date_means": "the date CISA says it added the entry to the catalog",
                 "caveat": "An entry says CISA lists the vulnerability as exploited. It does not say any system "
                           "here is affected."},
    "openfda": {"id": _recall_id, "date_field": "report_date", "show": ("category", "recalling_firm",
                                                                        "classification", "product_type", "state"),
                "date_means": "the date of the FDA enforcement report that carries the record",
                "caveat": "A bounded sample of the most recently reported records, not the full recall list. "
                          "Not an alert, and not a record of a recall's current status: the source says this "
                          "data must not be used for either."},
}


def _load_kev(store, rec, mint, edge, fact):
    vuln = mint("vulnerability", "cve", rec["cveID"], rec["vulnerabilityName"])
    vendor = mint("organization", "cisa-kev-vendor", rec["vendorProject"], rec["vendorProject"])
    product = mint("product", "cisa-kev-product", f"{rec['vendorProject']}/{rec['product']}", rec["product"])
    names = {"cveID": rec["cveID"], "vendorProject": rec["vendorProject"], "product": rec["product"]}
    added = iso(rec["dateAdded"])
    edge(vuln, "AFFECTS", product, names, added)
    edge(product, "PRODUCED_BY", vendor, names)
    fact(vuln, "listed_in_cisa_kev_on", rec["dateAdded"], {"cveID": rec["cveID"], "dateAdded": rec["dateAdded"]}, added)
    fact(vuln, "cisa_due_date", rec["dueDate"], {"cveID": rec["cveID"], "dueDate": rec["dueDate"]})
    for key, name in (("knownRansomwareCampaignUse", "known_ransomware_campaign_use_as_reported"), ("cwes", "cwes")):
        if key in rec:
            fact(vuln, name, rec[key], {"cveID": rec["cveID"], key: rec[key]})
    return vuln


def _load_recall(store, rec, mint, edge, fact):
    rid = _recall_id(rec)
    recall = mint("recall", "openfda-recall", rid, (rec.get("product_description") or "")[:120])
    firm = mint("organization", "openfda-firm", rec["recalling_firm"], rec["recalling_firm"])
    started = iso(rec.get("recall_initiation_date"))
    # NAMED_IN is neutral: the firm is the one the report names. It says nothing about fault or outcome.
    edge(firm, "NAMED_IN", recall, {"recall": rid, "recalling_firm": rec["recalling_firm"]}, started)
    for key, name in (("category", "category"), ("classification", "classification_as_reported"),
                      ("product_type", "product_type"), ("voluntary_mandated", "voluntary_or_mandated_as_reported"),
                      ("report_date", "report_date"), ("recall_initiation_date", "recall_initiation_date"),
                      ("state", "firm_state_as_reported"), ("country", "firm_country_as_reported"),
                      ("reason_for_recall", "reason_as_reported")):
        if rec.get(key):
            fact(recall, name, rec[key], {"recall": rid, key: rec[key]})
    return recall


_LOADERS = {"cisa-kev": _load_kev, "openfda": _load_recall}


def load(store, catalog, raw, adapters, target_id: str, *, created_by: str) -> dict:
    """Write the latest held copy of a target as entities and candidate assertions. Idempotent.

    A record already loaded with the same content is skipped, so it keeps citing
    the artifact it was first seen in; a record whose content changed is proposed
    again beside the earlier assertions, which are never altered.
    """
    copy = held_copy(catalog, raw, adapters, target_id)
    if copy is None:
        raise LookupError(f"no complete copy of {target_id} is held; run collect first")
    loader = _LOADERS.get(copy["source_id"])
    if loader is None:
        raise LookupError(f"no loader for source {copy['source_id']}")
    lifecycle = OPENFDA_LIFECYCLE if copy["source_id"] == "openfda" else ()
    artifact = copy["artifacts"][0] if len(copy["artifacts"]) == 1 else None
    made, entities, skipped = set(), set(), 0

    def mint(kind, namespace, external_id, label=""):
        eid = store.mint_entity(kind, namespace, external_id, label)
        entities.add(eid)
        return eid

    for rec in copy["records"]:
        content = {k: v for k, v in rec.items()
                   if k not in ("record_index", "source_total", "source_last_updated", "catalog_version", *lifecycle)}
        digest = hashlib.sha256(canonical_json(content).encode()).hexdigest()
        art = artifact or copy["artifacts"][("drug", "device", "food").index(rec["category"])]
        base = dict(source_id=copy["source_id"], jurisdiction="US", method=f"adapter:{copy['adapter']}",
                    created_by=created_by)

        def prov(fragment, valid_from=None):
            return dict(base, artifact_id=art, observed_at=copy["retrieved_at"], valid_from=valid_from,
                        evidence=canonical_json({"record_index": rec["record_index"], "fragment": fragment}))

        def edge(s, p, o, fragment, valid_from=None):
            made.add(graph.propose_edge(store, s, p, o, **prov(fragment, valid_from)))

        def fact(entity, key, value, fragment, valid_from=None):
            made.add(graph.propose_fact(store, entity, key, value, **prov(fragment, valid_from)))

        subject = mint(*_subject(copy["source_id"], rec))
        seen = store.db.execute(
            "SELECT 1 FROM assertion WHERE kind = 'fact' AND subject = ? AND predicate = 'source_record_sha256' "
            "AND object = ? AND source_id = ? LIMIT 1", (subject, json.dumps(digest), copy["source_id"])).fetchone()
        if seen:
            skipped += 1
            continue
        loader(store, rec, mint, edge, fact)
        fact(subject, "source_record_sha256", digest, {"record_sha256": digest})
    return {"target_id": target_id, "run": copy["run"], "retrieved_at": copy["retrieved_at"],
            "records": len(copy["records"]), "records_unchanged_and_skipped": skipped,
            "entities_touched": len(entities), "assertions_proposed": len(made), "status": "candidate",
            "note": "Nothing loaded here is reviewed. Names are the source's own and are not matched across sources."}


def _subject(source_id, rec):
    if source_id == "cisa-kev":
        return ("vulnerability", "cve", rec["cveID"], rec["vulnerabilityName"])
    return ("recall", "openfda-recall", _recall_id(rec), (rec.get("product_description") or "")[:120])


def changes(catalog, raw, adapters, since: str, until: str | None, sector_ids: list[str]) -> dict:
    """Records in the held copies whose source date falls in the window, per dataset target."""
    scope: dict[str, set] = {}
    for sid in sector_ids:
        for link in catalog.profiles[sid].targets:
            if catalog.targets[link.target_id].kind == "dataset":
                scope.setdefault(link.target_id, set()).add(sid)
    out, not_held = [], []
    for tid in sorted(scope):
        cfg = SOURCES.get(catalog.targets[tid].source_id)
        copy = held_copy(catalog, raw, adapters, tid) if cfg else None
        if copy is None:
            not_held.append(tid)
            continue
        items, undated = [], 0
        for rec in copy["records"]:
            d = iso(rec.get(cfg["date_field"]))
            if d is None:
                undated += 1
            elif d >= since and not (until and d > until):
                items.append({"id": cfg["id"](rec), "date": d, **{k: rec[k] for k in cfg["show"] if k in rec}})
        items.sort(key=lambda i: (i["date"], i["id"]), reverse=True)
        before = held_copy(catalog, raw, adapters, tid, back=1)
        new_ids = None
        if before is not None:
            old = {cfg["id"](r) for r in before["records"]}
            new_ids = sorted(cfg["id"](r) for r in copy["records"] if cfg["id"](r) not in old)
        out.append({
            "target_id": tid, "source_id": copy["source_id"], "label": catalog.targets[tid].label,
            "sectors": sorted(scope[tid]), "retrieved_at": copy["retrieved_at"], "run": copy["run"],
            "artifacts_sha256": copy["artifacts"], "records_held": len(copy["records"]),
            "date_field": cfg["date_field"], "date_means": cfg["date_means"],
            "records_in_window": len(items), "records_without_a_usable_date": undated,
            "items": items[:MAX_LISTED], "items_truncated": len(items) > MAX_LISTED,
            "not_in_the_previous_fetch": None if new_ids is None else {
                "previous_retrieved_at": before["retrieved_at"], "count": len(new_ids), "ids": new_ids[:MAX_LISTED]},
            "caveat": cfg["caveat"], "review_status": "unreviewed",
        })
    return {"targets": out, "not_held": not_held}

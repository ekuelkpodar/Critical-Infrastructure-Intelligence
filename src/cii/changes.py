"""What changed, and which sectors might need to look.

Built from the change-log and link-proposal records RegKG commits for each
part: dates, section numbers, document citations and hashes, never text.

Read every line of output with these in mind:
* `amendment_date` is the eCFR's own date for a change it shows. It is not a
  legal effective date.
* Federal Register documents are *candidates* that might explain a change.
  None is selected and none is reviewed.
* A sector is listed because its profile names the part as a discovery lead,
  not because the change applies to anyone in it.
"""
from __future__ import annotations

import hashlib
import json
import re

from . import regkg
from .catalog import Catalog
from .planner import canonical_json

CAVEATS = (
    "Amendment dates are the eCFR's own; none is a reviewed legal effective date.",
    "Candidate documents are listed, never selected, and are unreviewed.",
    "A sector appears because its profile names the part as a discovery lead; "
    "this is not a statement that the change applies to any entity.",
    "Parts RegKG does not hold are absent from this report, not unchanged.",
    "Dataset records are listed by the source's own date from the copy last fetched; a dataset that was "
    "not fetched is absent, not unchanged. A record listed for a sector says nothing about any entity in it.",
)
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _scope(catalog: Catalog, sector_ids: list[str]) -> dict[str, dict]:
    """part_id -> {'sectors', 'targets', 'sections' (None = whole part)} for the chosen sectors."""
    scope: dict[str, dict] = {}
    for sid in sector_ids:
        for link in catalog.profiles[sid].targets:
            t = catalog.targets[link.target_id]
            pid = regkg.part_id(t)
            if pid is None:
                continue
            s = scope.setdefault(pid, {"sectors": set(), "targets": set(), "sections": set(), "whole": False})
            s["sectors"].add(sid)
            s["targets"].add(t.target_id)
            if t.kind == "cfr_part":
                s["whole"] = True
            else:
                s["sections"].add(t.locator.rsplit("section:", 1)[1])
    return scope


def _reviewed_activities(store, pid: str) -> list[dict]:
    """Reviewed or approved provision -> activity relevance edges under a part, if a store is given."""
    if store is None:
        return []
    title, part = re.match(r"^/us/cfr/t(\d+)/pt(.+)$", pid).groups()
    rows = store.db.execute(
        "SELECT a.subject, a.object, s.status FROM assertion a JOIN assertion_status s USING (assertion_id) "
        "WHERE a.predicate = 'RELEVANT_TO_ACTIVITY' AND s.status IN ('reviewed','approved') "
        "AND (a.subject = ? OR a.subject LIKE ?) ORDER BY a.subject, a.object",
        (f"provision:{pid}", f"provision:/us/cfr/t{title}/s{part}.%"))
    return [{"provision": r[0].split(":", 1)[1], "activity": r[1].split(":", 1)[1], "status": r[2]} for r in rows]


def report(catalog: Catalog, checkout: regkg.RegKGCheckout, since: str, until: str | None = None,
           sector_ids: list[str] | None = None, store=None, raw=None, adapters=None) -> dict:
    for d in (since, until):
        if d is not None and not _ISO.match(d):
            raise ValueError(f"dates must be YYYY-MM-DD, got {d!r}")
    sectors = sorted(sector_ids or catalog.profiles)
    scope = _scope(catalog, sectors)
    changes, proposed, parts_read, not_held = [], [], [], []

    for pid in sorted(scope):
        sc = scope[pid]
        rec = checkout.part_record(pid)
        if rec is None:
            not_held.append(pid)
            continue
        stem = pid.strip("/").replace("/", "-")
        manifest = checkout._json("data", "corpus", f"{stem}.manifest.json")
        links = (checkout._json("data", "corpus", f"{stem}.links.json")
                 if "links" not in rec["missing_files"] else None)
        log = manifest["change_log"]
        parts_read.append({"part_id": pid, "manifest_sha256": rec["manifest_sha256"],
                           "change_log_artifact_sha256": log.get("artifact_sha256"),
                           "change_log_retrieved_at": log.get("retrieved_at"), "links_on_file": links is not None})
        proposals = {p["amendment_date"]: p for p in (links or {}).get("proposals", [])}
        wanted = None if sc["whole"] else sc["sections"]
        by_date: dict[str, list] = {}
        for e in log["events"]:
            d = e["amendment_date"]
            if d < since or (until and d > until):
                continue
            if wanted is not None and e["identifier"] not in wanted:
                continue
            by_date.setdefault(d, []).append(e)
        for d in sorted(by_date):
            events = by_date[d]
            prop = proposals.get(d)
            changes.append({
                "part_id": pid, "citation": manifest.get("citation"), "amendment_date": d,
                "scope": "whole part" if wanted is None else "sections " + ", ".join(sorted(wanted)),
                "units_changed": len(events),
                "sections": sorted({e["identifier"] for e in events if e["unit_type"] == "section"}),
                "appendices": sum(1 for e in events if e["unit_type"] == "appendix"),
                "removed": sum(1 for e in events if e.get("removed")),
                "marked_substantive_by_source": sum(1 for e in events if e.get("substantive")),
                "is_start_of_log": bool(prop and prop.get("outcome_any") == "log_start"),
                "candidate_documents": None if prop is None else [
                    {"citation": c.get("citation"), "document_number": c.get("document_number"),
                     "action": c.get("action"), "publication_date": c.get("publication_date"),
                     "effective_on_as_published": c.get("effective_on_as_published"),
                     "listed_because": c.get("basis"), "later_documents": len(c.get("later_documents") or []),
                     "raw_artifact_sha256": c.get("raw_artifact_sha256"), "selected": False}
                    for c in prop.get("candidates", [])],
                "sectors": sorted(sc["sectors"]), "targets": sorted(sc["targets"]),
                "reviewed_activity_links": _reviewed_activities(store, pid),
                "legal_effective_date": None,  # unknown until a person records one in RegKG
            })
        for pr in (links or {}).get("proposed_rules_naming_the_part", []):
            if pr.get("publication_date", "") >= since and not (until and pr["publication_date"] > until):
                proposed.append({"part_id": pid, "citation": pr.get("citation"),
                                 "document_number": pr.get("document_number"), "action": pr.get("action"),
                                 "publication_date": pr.get("publication_date"),
                                 "comments_close_on": pr.get("comments_close_on"),
                                 "sectors": sorted(sc["sectors"]), "binding": False})

    changes.sort(key=lambda c: (c["amendment_date"], c["part_id"]), reverse=True)
    proposed.sort(key=lambda p: (p["publication_date"], p["part_id"], p["document_number"] or ""), reverse=True)
    by_sector = {s: sum(1 for c in changes if s in c["sectors"]) for s in sectors}
    data = None
    if raw is not None:
        from . import datasets
        if adapters is None:
            from .adapters import ADAPTERS as adapters
        data = datasets.changes(catalog, raw, adapters, since, until, sectors)
    out = {
        "schema": "cii.changes/2", "since": since, "until": until, "sectors": sectors,
        "regkg_commit": checkout.commit(),
        "summary": {"changes": len(changes), "parts_with_changes": len({c["part_id"] for c in changes}),
                    "proposed_rules": len(proposed), "parts_read": len(parts_read),
                    "parts_not_held": len(not_held), "changes_by_sector": by_sector,
                    # None: no raw store was given, so datasets were not looked at (not "no change").
                    "dataset_records_in_window": None if data is None else sum(
                        t["records_in_window"] for t in data["targets"]),
                    "datasets_read": None if data is None else len(data["targets"]),
                    "datasets_not_held": None if data is None else len(data["not_held"])},
        "datasets": data,
        "changes": changes, "proposed_rules": proposed,
        "evidence": parts_read, "parts_not_held": not_held, "caveats": list(CAVEATS),
    }
    # Lets a recipient check the packet was not altered after export. Not a signature.
    out["packet_sha256"] = hashlib.sha256(canonical_json(out).encode()).hexdigest()
    return out


def verify_packet(packet: dict) -> bool:
    body = {k: v for k, v in packet.items() if k != "packet_sha256"}
    return hashlib.sha256(canonical_json(body).encode()).hexdigest() == packet.get("packet_sha256")

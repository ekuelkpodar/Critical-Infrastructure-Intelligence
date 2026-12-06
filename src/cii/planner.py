"""Deterministic, offline collection planner.

The planner only reads the catalog. It performs no network requests and no
writes; it answers "what would we fetch, how much, and for which sectors".
"""
from __future__ import annotations

import hashlib
import json

from .catalog import Catalog
from .models import SourceStatus

PLAN_SCHEMA = "cii.plan/1"
# Unmeasured planning defaults, used until a pilot fetch records real sizes.
DEFAULT_ESTIMATES = {
    "cfr_part": (2, 750_000),
    "cfr_section": (1, 60_000),
    "dataset": (1, 1_000_000),  # one bounded sample page, never a bulk pull
    "standard": (1, 20_000),
    "guidance": (1, 200_000),
}


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _job_id(source_id: str, locator: str) -> str:
    return hashlib.sha256(f"{source_id}\x00{locator}".encode()).hexdigest()[:16]


def _readiness(source) -> str:
    if source.status in (SourceStatus.blocked, SourceStatus.retired):
        return "blocked"
    if source.status == SourceStatus.candidate or source.rights_status == "unreviewed" or not source.hosts:
        return "needs_source_review"
    return "ready"


def build_plan(catalog: Catalog, sector_ids: list[str]) -> dict:
    """Return a dry-run plan. Same catalog + same sectors => identical plan_hash."""
    selected = sorted(set(sector_ids))
    unknown = [s for s in selected if s not in catalog.profiles]
    if unknown:
        raise KeyError(f"unknown sector(s): {', '.join(unknown)}")

    jobs: dict[tuple[str, str], dict] = {}
    references = 0
    for sid in selected:
        for link in catalog.profiles[sid].targets:
            references += 1
            t = catalog.targets[link.target_id]
            job = jobs.setdefault((t.source_id, t.locator), {"targets": {}, "priority": 3})
            job["targets"].setdefault(t.target_id, set()).add(sid)
            job["priority"] = min(job["priority"], link.priority)

    # A section whose whole part is already planned from the same source rides
    # along with the part instead of triggering a second fetch.
    for (src, loc) in sorted(jobs):
        parent = next(((s, l) for (s, l) in jobs if s == src and loc.startswith(l + "/")), None)
        if parent:
            child = jobs.pop((src, loc))
            for tid, sectors in child["targets"].items():
                jobs[parent]["targets"].setdefault(tid, set()).update(sectors)
            jobs[parent]["priority"] = min(jobs[parent]["priority"], child["priority"])

    out_jobs = []
    for (src, loc), job in sorted(jobs.items()):
        source = catalog.sources[src]
        primary = next(t for t in catalog.targets.values() if t.source_id == src and t.locator == loc)
        d_req, d_bytes = DEFAULT_ESTIMATES[primary.kind]
        sectors = sorted(set().union(*job["targets"].values()))
        out_jobs.append({
            "job_id": _job_id(src, loc),
            "source_id": src,
            "locator": loc,
            "kind": primary.kind,
            "layer": primary.layer,
            "priority": job["priority"],
            "readiness": _readiness(source),
            "hosts": list(source.hosts),
            "est_requests": primary.est_requests if primary.est_requests is not None else d_req,
            "est_bytes": primary.est_bytes if primary.est_bytes is not None else d_bytes,
            "estimate_basis": "declared" if primary.est_requests is not None else "default_unmeasured",
            "target_ids": sorted(job["targets"]),
            "sectors": sectors,  # reverse mapping: who needs this artifact
        })

    by_source: dict[str, dict] = {}
    for j in out_jobs:
        agg = by_source.setdefault(j["source_id"], {"jobs": 0, "est_requests": 0, "est_bytes": 0})
        agg["jobs"] += 1
        agg["est_requests"] += j["est_requests"]
        agg["est_bytes"] += j["est_bytes"]

    plan = {
        "schema": PLAN_SCHEMA,
        "dry_run": True,
        "taxonomy_version": catalog.taxonomy.version,
        "sectors": selected,
        "target_references": references,
        "job_count": len(out_jobs),
        "deduplicated": references - len(out_jobs),
        "est_requests": sum(j["est_requests"] for j in out_jobs),
        "est_bytes": sum(j["est_bytes"] for j in out_jobs),
        "readiness": {k: sum(1 for j in out_jobs if j["readiness"] == k)
                      for k in ("ready", "needs_source_review", "blocked")},
        "by_source": by_source,
        "jobs": out_jobs,
    }
    plan["plan_hash"] = hashlib.sha256(canonical_json(plan).encode()).hexdigest()
    return plan

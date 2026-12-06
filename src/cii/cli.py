"""Offline command-line console. No command here makes a network request."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from .catalog import CatalogError, load_catalog
from .coverage import sector_coverage
from .planner import build_plan
from .store import EvidenceStore


def _table(rows: list[list], header: list[str]) -> str:
    rows = [[str(c) for c in r] for r in rows]
    widths = [max(len(h), *(len(r[i]) for r in rows)) if rows else len(h) for i, h in enumerate(header)]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    return "\n".join([fmt.format(*header), fmt.format(*("-" * w for w in widths))] +
                     [fmt.format(*r) for r in rows])


def _select(cat, args) -> list[str]:
    if args.all:
        return sorted(cat.profiles)
    if args.pilot:
        return sorted(s.sector_id for s in cat.taxonomy.sectors if s.mvp_rank == 1)
    if not args.sectors:
        raise SystemExit("name at least one sector, or pass --all or --pilot")
    try:
        return [cat.resolve_sector(s) for s in args.sectors]
    except KeyError as e:
        raise SystemExit(e.args[0])


def cmd_validate(cat, args):
    print(f"OK: taxonomy {cat.taxonomy.version}: {len(cat.sectors)} sectors, {len(cat.profiles)} profiles, "
          f"{len(cat.sources)} sources, {len(cat.targets)} targets")


def cmd_list_sectors(cat, args):
    if args.json:
        return print(json.dumps([s.model_dump() for s in cat.taxonomy.sectors], indent=2))
    rows = [[s.number, s.sector_id, s.label, s.mvp_rank, cat.profiles[s.sector_id].status,
             len(cat.profiles[s.sector_id].sources), len(cat.profiles[s.sector_id].targets)]
            for s in sorted(cat.taxonomy.sectors, key=lambda s: s.number)]
    print(_table(rows, ["#", "sector_id", "label", "mvp", "profile", "sources", "targets"]))


def cmd_sources(cat, args):
    srcs = sorted(cat.sources.values(), key=lambda s: s.source_id)
    if args.json:
        return print(json.dumps([s.model_dump(mode="json") for s in srcs], indent=2))
    rows = [[s.source_id, s.status.value, s.access, s.rights_status, s.adapter_status,
             ",".join(s.hosts) or "-", s.owner] for s in srcs]
    print(_table(rows, ["source_id", "status", "access", "rights", "adapter", "hosts", "owner"]))


def cmd_plan(cat, args):
    if not args.dry_run:
        raise SystemExit("only --dry-run is available: collection adapters are not implemented yet")
    plan = build_plan(cat, _select(cat, args))
    if args.json:
        return print(json.dumps(plan, indent=2))
    print(f"DRY RUN (no network, no writes)  taxonomy {plan['taxonomy_version']}")
    print(f"sectors: {', '.join(plan['sectors'])}")
    print(f"{plan['target_references']} target references -> {plan['job_count']} jobs "
          f"({plan['deduplicated']} deduplicated)")
    print(f"estimated {plan['est_requests']} requests, {plan['est_bytes'] / 1e6:.1f} MB (unmeasured defaults)")
    print("readiness: " + ", ".join(f"{k}={v}" for k, v in plan["readiness"].items()))
    print()
    rows = [[j["job_id"], j["source_id"], j["locator"], j["priority"], j["readiness"], ",".join(j["sectors"])]
            for j in plan["jobs"]]
    print(_table(rows, ["job_id", "source", "locator", "pri", "readiness", "sectors"]))
    print(f"\nplan_hash {plan['plan_hash']}")


def cmd_coverage(cat, args):
    states = EvidenceStore(args.db).target_states() if args.db else {}
    as_of = args.as_of or date.today().isoformat()
    reports = [sector_coverage(cat, sid, as_of, states) for sid in _select(cat, args)]
    if args.json:
        return print(json.dumps(reports, indent=2))
    rows = []
    for r in reports:
        f = r["layers"]["federal"]
        pct = "-" if f["percent_complete"] is None else f"{f['percent_complete']}%"
        maturity = " ".join(f"{k}:{v}" for k, v in f["by_maturity"].items() if v) or "-"
        rows.append([r["sector_id"], f["selected_targets"], f["by_state"]["complete"], pct,
                     f["by_state"]["blocked"], f["relevance_review"]["candidate"], maturity,
                     r["sources"]["rights_unreviewed"], len(r["known_gaps"])])
    print(f"Federal layer, as of {as_of}. Denominator = selected targets. "
          "Other layers have no selected targets yet (see --json).")
    print(_table(rows, ["sector", "selected", "complete", "pct", "blocked", "unreviewed_links",
                        "maturity", "src_rights_unreviewed", "known_gaps"]))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cii", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, sectors=False):
        p = sub.add_parser(name, help=help_)
        p.set_defaults(fn=fn)
        p.add_argument("--json", action="store_true", help="machine-readable output")
        if sectors:
            p.add_argument("sectors", nargs="*", help="sector ids, labels or aliases")
            p.add_argument("--all", action="store_true", help="all 16 sectors")
            p.add_argument("--pilot", action="store_true", help="the six MVP rank-1 sectors")
        return p

    add("validate", cmd_validate, "validate the catalog")
    add("list-sectors", cmd_list_sectors, "show the 16-sector taxonomy")
    add("sources", cmd_sources, "show the source and rights registry")
    add("sector-plan", cmd_plan, "deduplicated collection plan", sectors=True).add_argument(
        "--dry-run", action="store_true", help="required: plan only, no network or writes")
    cov = add("sector-coverage", cmd_coverage, "coverage with explicit denominators", sectors=True)
    cov.add_argument("--db", help="evidence store with recorded target states")
    cov.add_argument("--as-of", help="report date (default: today)")

    args = ap.parse_args(argv)
    try:
        cat = load_catalog()
    except CatalogError as e:
        print(e, file=sys.stderr)
        return 1
    args.fn(cat, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())

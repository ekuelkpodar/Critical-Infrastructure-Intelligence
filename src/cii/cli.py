"""Offline command-line console. No command here makes a network request."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date

from .catalog import CatalogError, load_catalog
from .coverage import sector_coverage
from .planner import build_plan
from . import regkg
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
    from . import modules
    problems = modules.check(cat)
    if problems:
        raise SystemExit("modules do not match the catalog:\n  " + "\n  ".join(problems))
    print(f"OK: taxonomy {cat.taxonomy.version}: {len(cat.sectors)} sectors, {len(cat.profiles)} profiles, "
          f"{len(cat.sources)} sources, {len(cat.targets)} targets, {len(modules.load_all())} modules")


def cmd_modules(cat, args):
    from . import modules
    mods = [m.describe() for m in modules.load_all().values()]
    if args.json:
        return print(json.dumps({"interface": modules.INTERFACE_VERSION, "modules": mods}, indent=2))
    print(_table([[m["module_id"], m["kind"], ",".join(m["sector_ids"]) or "all", ",".join(m["adds_kinds"]) or "-",
                   ",".join(m["adds_predicates"] + m["widens"]) or "-", ",".join(m["datasets"]) or "-"] for m in mods],
                 ["module", "kind", "sectors", "adds kinds", "adds or widens predicates", "datasets bound"]))
    served = {s for m in mods for s in m["sector_ids"]}
    print(f"\n{len(served)} of {len(cat.sectors)} sectors have a module. The rest have a profile only.")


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
    rows = [[s.source_id, s.status.value, s.access, s.rights_status + ("*" if s.use_limit else ""), s.adapter_status,
             ",".join(s.hosts) or "-", s.owner] for s in srcs]
    print(_table(rows, ["source_id", "status", "access", "rights", "adapter", "hosts", "owner"]))
    for limit in sorted({s.use_limit for s in srcs if s.use_limit}):
        print(f"* use limit: {limit} ({', '.join(s.source_id for s in srcs if s.use_limit == limit)})")


def cmd_plan(cat, args):
    if not args.dry_run:
        raise SystemExit("only --dry-run is available here; fetch an approved dataset with: cii collect <target> --live")
    checkout = _checkout(args, required=False)
    plan = build_plan(cat, _select(cat, args), regkg.target_states(cat, checkout) if checkout else None)
    if args.json:
        return print(json.dumps(plan, indent=2))
    print(f"DRY RUN (no network, no writes)  taxonomy {plan['taxonomy_version']}")
    print(f"sectors: {', '.join(plan['sectors'])}")
    print(f"{plan['target_references']} target references -> {plan['job_count']} jobs "
          f"({plan['deduplicated']} deduplicated)")
    a = plan["actions"]
    if plan["regkg_consulted"]:
        print(f"law (RegKG): {a['held']} held, {a['regkg_resume']} partial, {a['regkg_ingest']} to ingest with add-part")
    else:
        print(f"law (RegKG): {a['regkg_unknown']} jobs, status unknown (pass --regkg)")
    print(f"datasets (here): {a['fetch']} to fetch, estimated {plan['est_requests']} requests, "
          f"{plan['est_bytes'] / 1e6:.1f} MB (unmeasured defaults)")
    print("dataset readiness: " + ", ".join(f"{k}={v}" for k, v in plan["readiness"].items()))
    print()
    rows = [[j["job_id"], j["source_id"], j["locator"], j["priority"], j["action"], ",".join(j["sectors"])]
            for j in plan["jobs"]]
    print(_table(rows, ["job_id", "source", "locator", "pri", "action", "sectors"]))
    print(f"\nplan_hash {plan['plan_hash']}")


def _checkout(args, required=True):
    path = args.regkg or os.environ.get("CII_REGKG_DIR")
    if not path:
        if required:
            raise SystemExit("pass --regkg PATH (a RegKG checkout) or set CII_REGKG_DIR")
        return None
    try:
        return regkg.RegKGCheckout(path)
    except FileNotFoundError as e:
        raise SystemExit(str(e))


def cmd_regkg_status(cat, args):
    report = regkg.status_report(cat, _checkout(args), args.store)
    if args.json:
        return print(json.dumps(report, indent=2))
    print(f"RegKG commit {report['regkg_commit']}  taxonomy {report['regkg_taxonomy_version']}  "
          f"{report['regkg_parts_on_file']} parts on file")
    print(f"{report['held']} of {report['cfr_targets']} CFR targets are held by RegKG. Nothing is reviewed.")
    rows = [[r["canonical_id"], r["state"], r["sections"] if r["sections"] is not None else "-",
             r["candidates_unreviewed"] if r["candidates_unreviewed"] is not None else "-", ",".join(r["sectors"])]
            for r in report["targets"]]
    print(_table(rows, ["canonical_id", "state", "sections", "unreviewed_candidates", "sectors"]))


def cmd_legacy_map(cat, args):
    try:
        m = regkg.load_industry_map(cat, _checkout(args, required=False))
    except ValueError as e:
        raise SystemExit(str(e))
    if args.json:
        return print(json.dumps(m, indent=2))
    print(f"RegKG taxonomy {m['regkg_taxonomy_version']}; every pairing is {m['status']}.")
    print(_table([[s, ", ".join(i) or "-"] for s, i in m["by_sector"].items()], ["sector", "regkg industries"]))
    print("\nno sector candidate: " + ", ".join(m["unmapped_industries"]))


def cmd_coverage(cat, args):
    states = {}
    checkout = _checkout(args, required=False)
    if checkout:
        states.update(regkg.target_states(cat, checkout))
    if args.db:
        states.update(EvidenceStore(args.db).target_states())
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
    print("CFR states: " + ("from RegKG committed records; complete = on file, not reviewed."
                            if checkout else "RegKG not consulted (pass --regkg)."))
    print(_table(rows, ["sector", "selected", "complete", "pct", "blocked", "unreviewed_links",
                        "maturity", "src_rights_unreviewed", "known_gaps"]))


def cmd_changes(cat, args):
    from . import changes
    sel = _select(cat, args) if (args.sectors or args.pilot) else sorted(cat.profiles)
    try:
        raw = None
        if args.raw:
            from .raw import RawStore
            raw = RawStore(args.raw)
        rep = changes.report(cat, _checkout(args), args.since, args.until, sel,
                             EvidenceStore(args.db) if args.db else None, raw)
    except ValueError as e:
        raise SystemExit(str(e))
    if args.packet:
        from pathlib import Path
        Path(args.packet).write_text(json.dumps(rep, indent=2), encoding="utf-8")
        print(f"wrote evidence packet {args.packet}  sha256 {rep['packet_sha256']}")
    if args.json:
        return print(json.dumps(rep, indent=2))
    sm = rep["summary"]
    print(f"Observed changes {rep['since']} to {rep['until'] or 'latest on file'}  (RegKG {str(rep['regkg_commit'])[:12]})")
    print(f"{sm['changes']} change dates across {sm['parts_with_changes']} parts; "
          f"{sm['parts_not_held']} selected parts are not held and are absent, not unchanged.")
    rows = []
    for c in rep["changes"]:
        docs = c["candidate_documents"]
        cand = "-" if docs is None else ("none" if not docs else "; ".join(d["citation"] or "?" for d in docs[:3])
                                         + (f" +{len(docs) - 3}" if len(docs) > 3 else ""))
        rows.append([c["amendment_date"], c["citation"], c["units_changed"], c["removed"], cand, ",".join(c["sectors"])])
    print(_table(rows, ["eCFR date", "part", "units", "removed", "candidate documents (unselected)", "sectors to look"]))
    if rep["proposed_rules"]:
        print("\nProposed rules naming a selected part (not binding):")
        print(_table([[p["publication_date"], p["citation"], p["part_id"], p["comments_close_on"] or "-",
                       ",".join(p["sectors"])] for p in rep["proposed_rules"]],
                     ["published", "citation", "part", "comments close", "sectors"]))
    if rep["datasets"] is None:
        print("\nDatasets: not looked at (pass --raw).")
    else:
        for t in rep["datasets"]["targets"]:
            print(f"\n{t['label']} ({t['source_id']}), fetched {t['retrieved_at']}: {t['records_in_window']} of "
                  f"{t['records_held']} held records dated in the window; sectors to look: {','.join(t['sectors'])}")
            cmp = t["compared_with_the_previous_fetch"]
            if cmp is None:
                print("  Not compared with an earlier fetch: only one copy read by this adapter is held.")
            else:
                print(f"  Against the fetch of {cmp['previous_retrieved_at']}: {cmp['added']['count']} added, "
                      f"{cmp['no_longer_listed']['count']} no longer listed, {cmp['changed']['count']} changed, "
                      f"{cmp['unchanged']} unchanged.")
                for label, ids in (("added", cmp["added"]["ids"]), ("no longer listed", cmp["no_longer_listed"]["ids"])):
                    if ids:
                        print(f"    {label}: {', '.join(ids[:10])}" + (" ..." if len(ids) > 10 else ""))
                for item in cmp["changed"]["items"][:10]:
                    print(f"    changed: {item['id']} ({', '.join(item['fields'])})")
                if cmp["no_longer_listed"]["count"]:
                    print("    No longer listed means absent from the copy fetched; it is not a finding that anything ended.")
            cols = [k for k in ("vendorProject", "product", "category", "recalling_firm", "classification")
                    if any(k in i for i in t["items"])]
            if t["items"]:
                print(_table([[i["date"], i["id"]] + [str(i.get(k, "-"))[:40] for k in cols] for i in t["items"][:15]],
                             ["date", "id"] + cols))
                if len(t["items"]) > 15:
                    print(f"  ... and {t['records_in_window'] - 15} more (--json for all)")
            print(f"  * {t['caveat']}")
        if rep["datasets"]["not_held"]:
            print(f"\nDatasets not fetched, so absent: {', '.join(rep['datasets']['not_held'])}")
    print()
    for c in rep["caveats"]:
        print("* " + c)


def cmd_review_queue(cat, args):
    store = EvidenceStore(args.db)
    q = ("SELECT a.assertion_id, a.kind, a.subject, a.predicate, a.object, a.source_id, a.method, s.status "
         "FROM assertion a JOIN assertion_status s USING (assertion_id) WHERE s.status = ?")
    params = [args.status]
    if args.kind:
        q += " AND a.kind = ?"
        params.append(args.kind)
    rows = [dict(r) for r in store.db.execute(q + " ORDER BY a.assertion_id LIMIT ?", (*params, args.limit))]
    if args.json:
        return print(json.dumps([store.get(r["assertion_id"]) for r in rows], indent=2))
    print(_table([[r["assertion_id"], r["kind"], r["subject"], r["predicate"], r["object"][:40], r["method"]]
                  for r in rows], ["assertion", "kind", "subject", "predicate", "object", "proposed by"]))
    total = store.db.execute("SELECT COUNT(*) FROM assertion_status WHERE status = ?", (args.status,)).fetchone()[0]
    print(f"\n{len(rows)} shown of {total} with status {args.status}. `cii decide` records a decision.")


def cmd_decide(cat, args):
    from .store import ReviewError
    store = EvidenceStore(args.db)
    try:
        before = store.get(args.assertion)
        store.decide(args.assertion, args.decision, args.actor, args.note)
    except KeyError:
        raise SystemExit(f"unknown assertion {args.assertion}")
    except ReviewError as e:
        raise SystemExit(f"refused: {e}")
    print(f"{args.assertion}: {before['status']} -> {args.decision} by {args.actor}")


def cmd_collect(cat, args):
    from .adapters import ADAPTERS
    from .collect import Collector, HttpTransport
    from .raw import RawStore
    c = Collector(cat, RawStore(args.raw), HttpTransport(), ADAPTERS, live=args.live,
                  max_requests_per_source=args.max_requests, min_refresh_seconds=args.min_age_minutes * 60)
    store = EvidenceStore(args.db) if args.db else None
    result = c.collect(args.target, store=store if c.gate(args.target) is None else None)
    result.pop("records", None)
    print(json.dumps(result, indent=2))
    return 0 if result["state"] == "complete" else 2


def cmd_load(cat, args):
    from . import datasets
    from .adapters import ADAPTERS
    from .raw import RawStore
    try:
        result = datasets.load(EvidenceStore(args.db), cat, RawStore(args.raw), ADAPTERS, args.target,
                               created_by=args.actor)
    except LookupError as e:
        raise SystemExit(str(e))
    print(json.dumps(result, indent=2))


def cmd_evaluate(cat, args):
    import tempfile
    from . import evaluate
    from .adapters import ADAPTERS
    from .raw import RawStore
    if args.audit:
        if not (args.db and args.raw):
            raise SystemExit("--audit needs --db and --raw")
        out = evaluate.audit(EvidenceStore(args.db), cat, RawStore(args.raw), ADAPTERS)
        if args.json:
            print(json.dumps(out, indent=2))
        else:
            print(f"{out['assertions']} assertions re-checked against the artifacts they cite")
            print(_table([[src, c["matches"], c["mismatch"], c["unresolved"], c["not_checkable"]]
                          for src, c in sorted(out["by_source"].items())],
                         ["source", "match the record", "mismatch", "artifact missing", "not checkable"]))
            for e in out["examples"]:
                print(f"  {e['problem']}: {e['assertion_id']} ({e['source_id']})")
            print("\n" + ("PASS" if out["passed"] else "FAIL") + ". " + out["note"])
        return 0 if out["passed"] else 1
    try:
        gold = evaluate.load_gold(args.gold)
        with tempfile.TemporaryDirectory() as tmp:
            store, raw = evaluate.build_corpus(gold, cat, ADAPTERS, tmp)
            out = evaluate.run(gold, store, cat, raw, ADAPTERS)
    except (OSError, evaluate.GoldError) as e:
        raise SystemExit(str(e))
    if args.json:
        print(json.dumps(out, indent=2))
        return 0 if out["passed"] else 1
    o, c, d = out["outcomes"], out["citations"], out["default_view"]
    print(f"{out['gold']} ({out['corpus_is']} corpus): {out['questions']} questions")
    print(f"  answered correctly        {out['accuracy']['correct']} of {out['accuracy']['of']}"
          f"  (wrong {o['wrong']}, wrongly said unknown {o['missed']})")
    print(f"  said unknown when it must {out['abstention']['abstained']} of {out['abstention']['of']}"
          f"  (answered without evidence {o['unsupported']})")
    print(f"  citations                 {c['given']} given; {c['artifact_found_and_hash_verified']} artifacts verified; "
          f"{c['match_the_source_record']} match the record; {c['carry_the_answer']} carry the answer")
    print(f"  default view              {d['answers']} answers; {d['resting_on_unreviewed_evidence']} resting on "
          f"unreviewed evidence")
    for r in out["rows"]:
        if r["outcome"] in ("wrong", "missed", "unsupported") or r["citation_problems"]:
            print(f"  ! {r['id']}: {r['outcome']}; expected {json.dumps(r['expected'])}, got {json.dumps(r['answer'])}"
                  + "".join(f"\n      {p}" for p in r["citation_problems"]))
    print("\n" + ("PASS" if out["passed"] else "FAIL") + ". " + out["note"])
    return 0 if out["passed"] else 1


def cmd_dashboard(cat, args):
    from pathlib import Path
    from . import dashboard
    store = EvidenceStore(args.db) if args.db else None
    states = store.target_states() if store else {}
    only = [cat.resolve_sector(s) for s in args.sector] if args.sector else None
    raw = None
    if args.raw:
        from .raw import RawStore
        raw = RawStore(args.raw)
    html = dashboard.render(cat, args.as_of or date.today().isoformat(), _checkout(args, required=False), states, only,
                            raw=raw, store=store, fixture_sources=_fixture_sources(cat, "eval/gold.yaml"))
    Path(args.out).write_text(html, encoding="utf-8")
    print(f"wrote {args.out} ({len(html)} bytes)")


def cmd_serve(cat, args):
    from . import api
    store = EvidenceStore(args.db) if args.db else None
    try:
        raw = None
        if args.raw:
            from .raw import RawStore
            raw = RawStore(args.raw)
        only = [cat.resolve_sector(s) for s in args.sector] if args.sector else None
        server = api.make_server(api.Context(cat, store, _checkout(args, required=False), raw, only,
                                             _fixture_sources(cat, "eval/gold.yaml")),
                                 args.host, args.port)
    except ValueError as e:
        raise SystemExit(str(e))
    print(f"read-only API on http://{args.host}:{args.port}/v2/sectors (loopback only, Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def _fixture_sources(cat, path):
    """Which adapters the gold set runs on fixtures; None when there is no gold set to read."""
    from . import evaluate, status
    if not path or not os.path.exists(path):
        return None
    return status.fixture_sources(cat, evaluate.load_gold(path))


def cmd_status(cat, args):
    from . import status
    from .adapters import ADAPTERS
    raw = None
    if args.raw:
        from .raw import RawStore
        raw = RawStore(args.raw)
    rep = status.report(cat, ADAPTERS, _select(cat, args) if (args.sectors or args.pilot) else None,
                        fixture_sources=_fixture_sources(cat, args.gold), raw=raw,
                        store=EvidenceStore(args.db) if args.db else None)
    if args.json:
        return print(json.dumps(rep, indent=2))
    if args.markdown:
        return print(status.markdown(rep), end="")
    print(_table([[s["sector_id"], s["mvp_rank"], s["module"] or "-", s["maturity"],
                   next((l["level"] + ": " + l["evidence"] for l in s["levels"] if l["state"] != "met"), "")[:88]]
                  for s in rep["sectors"]], ["sector", "rank", "module", "maturity", "next level, and why it is not met"]))
    if args.verbose:
        for s in rep["sectors"]:
            print(f"\n{s['sector_id']}  {s['maturity']}")
            for l in s["levels"]:
                print(f"  {l['level']}  {l['state']:<12} {l['evidence']}")
            print("  capabilities: " + ", ".join(f"{c['capability']}={'on' if c['enabled'] else 'off'}" for c in s["capabilities"]))
    print("\n" + rep["note"])


def cmd_analytics(cat, args):
    from . import graph, modules, query
    sid = cat.resolve_sector(args.sector)
    mod = modules.for_sector(sid)
    if mod is None or not mod.analytics:
        raise SystemExit(f"sector {sid} has no analytics: " + ("its module declares none" if mod else "it has no module"))
    if not args.analytic:
        if args.json:
            return print(json.dumps([a.describe() for a in mod.analytics], indent=2))
        return print(_table([[a.analytic_id, a.title, ",".join(a.sources)] for a in mod.analytics],
                            ["analytic", "question", "rests on"]))
    one = next((a for a in mod.analytics if a.analytic_id == args.analytic), None)
    if one is None:
        raise SystemExit(f"no analytic {args.analytic!r} in sector {sid}")
    if not args.db:
        raise SystemExit("--db is required to answer")
    statuses = graph.STATUSES if args.include_candidates else ("reviewed", "approved")
    out = query.find(EvidenceStore(args.db), one.kind, one.where, one.follow, statuses, args.limit, one.count_by,
                     sources=one.sources)
    if args.json:
        return print(json.dumps({"analytic": one.describe(), "answer": out}, indent=2))
    print(one.title)
    _print_find(out, args.limit)
    print("\nRead this as: " + one.caveat)


def cmd_find(cat, args):
    from . import graph, query
    if not args.db:
        raise SystemExit("--db is required")
    statuses = graph.STATUSES if args.include_candidates else ("reviewed", "approved")
    try:
        out = query.find(EvidenceStore(args.db), args.kind, args.where, args.follow, statuses, args.limit, args.count_by)
    except query.QueryError as e:
        raise SystemExit(str(e))
    if args.json:
        return print(json.dumps(out, indent=2))
    _print_find(out, args.limit)


def _print_find(out, limit):
    def short(v):
        return (json.dumps(v) if isinstance(v, (dict, list)) else str(v))[:70]
    print(f"{out['matched']} {out['kind']} entities match" + (f" ({out['returned']} shown)" if out["truncated"] else "")
          + (": " + " and ".join(out["where"]) if out["where"] else ""))
    if out["counts"] is not None:
        if out["count_by"] == "related":
            print(_table([[c["entities"], c["kind"], c["label"] or c["external_id"] or c["id"]] for c in out["counts"][:limit]],
                         ["entities", "kind", "reached by " + " then ".join(out["follow"])]))
        else:
            print(_table([[c["entities"], "(nothing recorded)" if c["value"] is None else c["value"]]
                          for c in out["counts"][:limit]], ["entities", out["count_by"]]))
    else:
        rows = []
        for r in out["results"]:
            e = r["entity"]
            rows.append([e["external_id"] or e["id"], (e["label"] or "")[:40],
                         "; ".join(short(v) for v in {m["fact"]: m["value"] for m in reversed(r["matched"])}.values()),
                         ", ".join((x["label"] or x["external_id"] or x["id"])[:30] for x in r.get("related", [])[:3]),
                         ",".join(sorted({m["status"] for m in r["matched"]}))])
        print(_table(rows, ["entity", "label", "matched value", "related", "status"]))
    print("\n" + out["note"])


def cmd_neighborhood(cat, args):
    from . import graph
    if not args.db:
        raise SystemExit("--db is required")
    statuses = graph.STATUSES if args.include_candidates else ("reviewed", "approved")
    try:
        out = graph.neighborhood(EvidenceStore(args.db), args.entity, args.depth, statuses, args.limit)
    except graph.GraphError as e:
        raise SystemExit(str(e))
    if args.json:
        return print(json.dumps(out, indent=2))
    print(_table([[e["status"], e["subject"], e["predicate"], e["object"], e["source_id"]] for e in out["edges"]],
                 ["status", "subject", "predicate", "object", "source"]))
    print(f"\n{len(out['edges'])} edges, {len(out['nodes'])} nodes" + (" (truncated)" if out["truncated"] else ""))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cii", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, sectors=False):
        p = sub.add_parser(name, help=help_)
        p.set_defaults(fn=fn)
        p.add_argument("--json", action="store_true", help="machine-readable output")
        p.add_argument("--regkg", help="path to a RegKG checkout (default: $CII_REGKG_DIR)")
        if sectors:
            p.add_argument("sectors", nargs="*", help="sector ids, labels or aliases")
            p.add_argument("--all", action="store_true", help="all 16 sectors")
            p.add_argument("--pilot", action="store_true", help="the six MVP rank-1 sectors")
        return p

    add("validate", cmd_validate, "validate the catalog")
    add("modules", cmd_modules, "sector and engine modules and what each adds")
    add("list-sectors", cmd_list_sectors, "show the 16-sector taxonomy")
    add("sources", cmd_sources, "show the source and rights registry")
    add("sector-plan", cmd_plan, "deduplicated collection plan", sectors=True).add_argument(
        "--dry-run", action="store_true", help="required: plan only, no network or writes")
    add("regkg-status", cmd_regkg_status, "which CFR targets RegKG already holds").add_argument(
        "--store", help="RegKG canonical.sqlite, opened read-only, for assertion counts")
    add("legacy-map", cmd_legacy_map, "RegKG's 50 industries mapped to the 16 sectors")
    cov = add("sector-coverage", cmd_coverage, "coverage with explicit denominators", sectors=True)
    cov.add_argument("--db", help="evidence store with recorded target states")
    cov.add_argument("--as-of", help="report date (default: today)")

    ch = add("changes", cmd_changes, "observed CFR changes and the sectors that might need to look", sectors=True)
    ch.add_argument("--since", required=True, help="YYYY-MM-DD")
    ch.add_argument("--until", help="YYYY-MM-DD")
    ch.add_argument("--db", help="evidence store, to show reviewed activity links")
    ch.add_argument("--raw", help="raw artifact store, to include what is new in fetched datasets")
    ch.add_argument("--packet", help="also write the report as a hash-stamped JSON evidence packet")
    rq = add("review-queue", cmd_review_queue, "assertions waiting for a decision")
    rq.add_argument("--db", required=True)
    rq.add_argument("--status", default="candidate", choices=["candidate", "reviewed", "approved", "rejected"])
    rq.add_argument("--kind", help="edge or fact")
    rq.add_argument("--limit", type=int, default=50)
    dec = add("decide", cmd_decide, "record your own review decision on one assertion")
    dec.add_argument("assertion")
    dec.add_argument("decision", choices=["reviewed", "approved", "rejected"])
    dec.add_argument("--db", required=True)
    dec.add_argument("--actor", required=True, help="who is deciding; must not be the proposer")
    dec.add_argument("--note", default="")
    col = add("collect", cmd_collect, "fetch one dataset target (refused unless its source is verified)")
    col.add_argument("target")
    col.add_argument("--raw", required=True, help="directory for the raw artifact store")
    col.add_argument("--db", help="evidence store to record the target state in")
    col.add_argument("--live", action="store_true", help="required to make any network request")
    col.add_argument("--max-requests", type=int, default=20)
    col.add_argument("--min-age-minutes", type=int, default=60,
                     help="do not ask a source again while the held copy is younger than this (0: always ask)")
    ld = add("load", cmd_load, "write a fetched dataset into the evidence store as unreviewed candidates (no network)")
    ld.add_argument("target")
    ld.add_argument("--raw", required=True, help="raw artifact store written by collect")
    ld.add_argument("--db", required=True, help="evidence store")
    ld.add_argument("--actor", default="cii-loader", help="recorded as the proposer")
    ev = add("evaluate", cmd_evaluate, "score the gold questions, or re-check a store's citations (no network)")
    ev.add_argument("--gold", default="eval/gold.yaml", help="gold set to score (default: eval/gold.yaml)")
    ev.add_argument("--audit", action="store_true", help="instead, re-check every assertion in --db against --raw")
    ev.add_argument("--db", help="evidence store to audit")
    ev.add_argument("--raw", help="raw artifact store the evidence cites")
    dash = add("dashboard", cmd_dashboard, "write a self-contained offline coverage page")
    dash.add_argument("--out", required=True)
    dash.add_argument("--sector", action="append", help="only this sector (repeatable)")
    dash.add_argument("--raw", help="raw artifact store, to show which datasets have been fetched")
    dash.add_argument("--db", help="evidence store with recorded target states")
    dash.add_argument("--as-of")
    srv = add("serve", cmd_serve, "local read-only /v2 API")
    srv.add_argument("--db", help="evidence store")
    srv.add_argument("--raw", help="raw artifact store, so /v2/changes includes datasets")
    srv.add_argument("--sector", action="append", help="serve only this sector (repeatable): one sector application")
    srv.add_argument("--host", default="127.0.0.1")
    srv.add_argument("--port", type=int, default=8765)
    fd = add("find", cmd_find, "entities whose recorded facts meet conditions, with citations (no network)")
    fd.add_argument("kind", help="entity kind, e.g. facility, vulnerability, enforcement_action")
    fd.add_argument("--where", action="append", default=[], metavar="FACT[.FIELD]OP VALUE",
                    help="e.g. 'nvd_cvss_as_published.baseScore>=9'; operators = != ^= (starts with) ~= (contains) >= <= > <")
    fd.add_argument("--follow", action="append", default=[], metavar="PREDICATE",
                    help="walk an edge from each match; put ~ in front to walk it backwards; repeatable")
    fd.add_argument("--count-by", help="a fact[.field] to count matches by, or 'related' for what --follow reaches")
    fd.add_argument("--db", help="evidence store")
    fd.add_argument("--limit", type=int, default=25)
    fd.add_argument("--include-candidates", action="store_true", help="also search unreviewed evidence, labelled")

    st = add("status", cmd_status, "each sector's product maturity and capabilities, worked out from code and data",
             sectors=True)
    st.add_argument("--raw", help="raw artifact store, to measure what has been collected")
    st.add_argument("--db", help="evidence store, to measure what has been loaded and reviewed")
    st.add_argument("--gold", default="eval/gold.yaml", help="gold set that says which adapters run on fixtures")
    st.add_argument("--verbose", action="store_true", help="every level with its evidence")
    st.add_argument("--markdown", action="store_true", help="the sector matrix as a Markdown table")
    an = add("analytics", cmd_analytics, "a sector's stored questions, answered from evidence with citations")
    an.add_argument("sector")
    an.add_argument("analytic", nargs="?", help="which one to answer; omit to list them")
    an.add_argument("--db", help="evidence store")
    an.add_argument("--limit", type=int, default=15)
    an.add_argument("--include-candidates", action="store_true", help="also count unreviewed evidence, labelled")
    nb = add("neighborhood", cmd_neighborhood, "edges around one entity, with citations")
    nb.add_argument("entity")
    nb.add_argument("--db", help="evidence store")
    nb.add_argument("--depth", type=int, default=1)
    nb.add_argument("--limit", type=int, default=100)
    nb.add_argument("--include-candidates", action="store_true", help="also show unreviewed edges, labelled")

    args = ap.parse_args(argv)
    try:
        cat = load_catalog()
    except CatalogError as e:
        print(e, file=sys.stderr)
        return 1
    return args.fn(cat, args) or 0


if __name__ == "__main__":
    sys.exit(main())

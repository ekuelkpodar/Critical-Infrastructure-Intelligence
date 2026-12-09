"""Where each sector really stands, worked out from the code and the data held, never declared.

Two scales are kept apart. Coverage maturity (cii.coverage) says how far each
legal or dataset target has been collected. Product maturity, here, says how
far a sector's software has come:

    M0  taxonomy entry and profile exist
    M1  module registered
    M2  ontology or record schemas implemented, with data bound or consumed
    M3  adapters validated on fixtures
    M4  approved real data collected and loaded
    M5  evidence-backed queries and analytics
    M6  reviewed real-data evaluation and usable dashboard
    M7  security and operational readiness validated

A level counts only when every level below it holds. A level that needs a raw
store or an evidence store to check is "not measured" without one; it is never
assumed. M6 needs a person's review and M7 needs security work that does not
exist, so no sector can reach either today, whatever a document says.
"""
from __future__ import annotations

from . import modules

LEVELS = (
    ("M0", "Sector taxonomy and profile exist"),
    ("M1", "Module registered"),
    ("M2", "Ontology and record schemas implemented"),
    ("M3", "Dataset adapters validated on fixtures"),
    ("M4", "Approved real data collected and loaded"),
    ("M5", "Evidence-backed queries and analytics"),
    ("M6", "Reviewed real-data evaluation and usable dashboard"),
    ("M7", "Security and operational readiness validated"),
)
# The eight shared capabilities, and the module that provides each where one exists.
CAPABILITIES = (
    ("knowledge_graph", "Knowledge graph and ontology", "core"),
    ("regulatory", "Regulatory intelligence", "core (RegKG reader)"),
    ("cyber", "Defensive cybersecurity", "cyber"),
    ("supply_chain", "Supply chain intelligence", None),
    ("economic", "Economic and market intelligence", "economic"),
    ("scientific", "Scientific and technology intelligence", None),
    ("systemic_risk", "Network science and systemic risk", None),
    ("agentic", "Governed agentic intelligence", None),
)
REVIEWED = ("reviewed", "approved")


def _v(x) -> str:
    return str(getattr(x, "value", x))


def _collected(raw) -> dict[str, int]:
    """source -> successful fetches on record in a raw store."""
    out: dict[str, int] = {}
    for r in raw.records():
        if r.get("ok") and r.get("sha256") and r.get("rights_status") == "approved":
            out[r["source_id"]] = out.get(r["source_id"], 0) + 1
    return out


def _held(store) -> dict[str, dict[str, int]]:
    """source -> {status: assertions} in an evidence store."""
    out: dict[str, dict[str, int]] = {}
    for r in store.db.execute("SELECT a.source_id, s.status, COUNT(*) n FROM assertion a JOIN assertion_status s "
                              "USING (assertion_id) GROUP BY 1, 2"):
        out.setdefault(r["source_id"], {})[r["status"]] = r["n"]
    return out


def sector_status(catalog, sector_id: str, adapters: dict, *, fixture_sources=None, raw=None, store=None,
                  collected=None, held=None) -> dict:
    """One sector's product maturity, each level with the reason it holds or does not."""
    if sector_id not in catalog.sectors:
        raise KeyError(sector_id)
    mod = modules.for_sector(sector_id)
    collected = collected if collected is not None else (_collected(raw) if raw is not None else None)
    held = held if held is not None else (_held(store) if store is not None else None)
    own = sorted({b.source_id for b in mod.datasets}) if mod else []
    uses = sorted(mod.consumes) if mod else []
    usable = own + uses
    checks: list[tuple[bool | None, str]] = []          # True, False, or None for "not measured"

    checks.append((True, f"profile status: {catalog.profiles[sector_id].status}"))
    checks.append((mod is not None, f"module {mod.module_id} v{mod.version}" if mod else "no module; profile only"))
    if mod:
        ext = mod.ontology
        vocab = sorted(ext.kinds) + sorted(ext.predicates) + sorted(ext.widen) + sorted(mod.schemas)
        ok = bool(vocab) and bool(usable)
        checks.append((ok, (f"adds {', '.join(vocab)}; " if vocab else "adds no vocabulary or schema; ")
                       + (f"binds {', '.join(own) or 'nothing'}" + (f", consumes {', '.join(uses)}" if uses else ""))))
        with_adapter = [s for s in usable if s in adapters]
        if fixture_sources is None:
            checks.append((None, "not measured: no gold set given to say which adapters run on fixtures"))
        else:
            on_fixtures = [s for s in with_adapter if s in fixture_sources]
            checks.append((bool(on_fixtures), f"adapters exercised on fixtures: {', '.join(on_fixtures) or 'none'}"
                           + (f"; without an adapter: {', '.join(s for s in usable if s not in adapters)}"
                              if set(usable) - set(adapters) else "")))
        approved = [s for s in with_adapter if _v(catalog.sources[s].status) == "verified"
                    and _v(catalog.sources[s].rights_status) == "approved"]
        if collected is None or held is None:
            checks.append((None, "not measured: needs a raw store and an evidence store"))
        else:
            real = [s for s in approved if collected.get(s) and held.get(s)]
            checks.append((bool(real), f"collected and loaded: {', '.join(real) or 'none'}"
                           + ("" if real else f" (approved to fetch: {', '.join(approved) or 'none'})")))
        if held is None:
            checks.append((None, "not measured: needs an evidence store"))
        else:
            answerable = [a.analytic_id for a in mod.analytics if all(held.get(s) for s in a.sources)]
            checks.append((bool(answerable), f"{len(answerable)} of {len(mod.analytics)} analytics have evidence to "
                           f"answer from" + (f": {', '.join(answerable)}" if answerable else "")))
        reviewed = sum(n for s in usable for st, n in (held or {}).get(s, {}).items() if st in REVIEWED)
        checks.append((False, f"{reviewed} reviewed assertions; no reviewed gold set over real data exists, and "
                              f"review needs a person other than the proposer"))
        checks.append((False, "authentication, authorization and tenant isolation are not built"))
    levels, level, open_ = [], None, True
    for (code, meaning), (ok, why) in zip(LEVELS, checks):
        state = "met" if ok else "not measured" if ok is None else "not met"
        if open_ and ok:
            level = code
        else:
            open_ = False
        levels.append({"level": code, "meaning": meaning, "state": state, "evidence": why})
    for code, meaning in LEVELS[len(checks):]:
        levels.append({"level": code, "meaning": meaning, "state": "not met", "evidence": "needs a registered module"})
    engines = {m.module_id: m for m in modules.load_all().values() if m.kind == "engine"}
    consumed_engines = {modules.owner(s).module_id for s in uses}
    caps = []
    for cap, label, provider in CAPABILITIES:
        if cap == "knowledge_graph":
            on, why = bool(usable), "entities, edges and facts with citations" if usable else "no data bound or consumed"
        elif cap == "regulatory":
            n = sum(1 for l in catalog.profiles[sector_id].targets if catalog.targets[l.target_id].kind == "cfr_part")
            on, why = n > 0, f"{n} CFR parts in the discovery scope; candidate relevance only, never applicability"
        elif provider in engines:
            on = provider in consumed_engines
            why = f"consumes the {provider} engine" if on else f"the {provider} engine exists; this sector does not consume it"
        else:
            on, why = False, "engine not built"
        caps.append({"capability": cap, "label": label, "enabled": on, "why": why})
    return {"sector_id": sector_id, "label": catalog.sectors[sector_id].label,
            "mvp_rank": catalog.sectors[sector_id].mvp_rank, "module": mod.module_id if mod else None,
            "maturity": level, "levels": levels, "capabilities": caps,
            "binds": own, "consumes": uses, "analytics": [a.analytic_id for a in mod.analytics] if mod else []}


def report(catalog, adapters: dict, sector_ids=None, *, fixture_sources=None, raw=None, store=None) -> dict:
    collected = _collected(raw) if raw is not None else None
    held = _held(store) if store is not None else None
    rows = [sector_status(catalog, sid, adapters, fixture_sources=fixture_sources, collected=collected, held=held)
            for sid in sorted(sector_ids or catalog.sectors)]
    return {"levels": [{"level": c, "meaning": m} for c, m in LEVELS], "sectors": rows,
            "measured_with": {"gold_set": fixture_sources is not None, "raw_store": raw is not None,
                              "evidence_store": store is not None},
            "note": "Product maturity is worked out from the code and the data held. It is separate from target "
                    "coverage. A registered module is not a finished product; M6 needs human review and M7 needs "
                    "security work that does not exist yet."}


def fixture_sources(catalog, gold: dict) -> set[str]:
    """The sources whose adapters a gold set's corpus runs."""
    return {catalog.targets[c["target_id"]].source_id for c in gold.get("corpus") or ()}


def markdown(rep: dict) -> str:
    """The sector matrix as a table. docs/SECTOR_MATRIX.md is this, checked by a test."""
    head = "| Sector | Rank | Module | Maturity | Binds | Consumes | Analytics | Capabilities on |\n|---|---|---|---|---|---|---|---|\n"
    rows = []
    for s in rep["sectors"]:
        caps = ", ".join(c["capability"] for c in s["capabilities"] if c["enabled"])
        rows.append(f"| {s['label']} (`{s['sector_id']}`) | {s['mvp_rank']} | {s['module'] or '-'} | {s['maturity']} | "
                    f"{', '.join(s['binds']) or '-'} | {', '.join(s['consumes']) or '-'} | {len(s['analytics'])} | {caps or '-'} |")
    return head + "\n".join(rows) + "\n"

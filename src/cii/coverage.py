"""Coverage reporting with explicit denominators.

Percent complete is always complete selected targets / selected targets for a
scoped slice. The number of profiles or planned jobs is never "coverage".
"""
from __future__ import annotations

from .catalog import Catalog

TARGET_STATES = ("planned", "attempted", "complete", "partial", "blocked", "stale")
MATURITY = {
    0: "identified", 1: "mapped", 2: "ingested", 3: "extracted",
    4: "reviewed", 5: "enriched", 6: "monitored", 7: "product_validated",
}
LAYERS = ("federal", "state", "territorial", "tribal", "local", "private_standard")


def sector_coverage(catalog: Catalog, sector_id: str, as_of: str,
                    target_states: dict[str, dict] | None = None) -> dict:
    """Build a coverage record for one sector.

    target_states maps target_id -> {"state": ..., "maturity": int}; targets
    with no recorded event are `planned` at L1 (in the catalog, linked to a
    source, nothing fetched).
    """
    profile = catalog.profiles[sector_id]
    states = target_states or {}
    layers = {}
    for layer in LAYERS:
        links = [l for l in profile.targets if catalog.targets[l.target_id].layer == layer]
        by_state = dict.fromkeys(TARGET_STATES, 0)
        by_maturity = {f"L{n}": 0 for n in MATURITY}
        for link in links:
            rec = states.get(link.target_id, {})
            by_state[rec.get("state", "planned")] += 1
            by_maturity[f"L{rec.get('maturity', 1)}"] += 1
        selected = len(links)
        layers[layer] = {
            "selected_targets": selected,  # the denominator
            "scope_status": "selected" if selected else (
                "not_selected" if layer in profile.unselected_layers else "undeclared"),
            "by_state": by_state,
            "by_maturity": by_maturity,
            "percent_complete": round(100 * by_state["complete"] / selected, 1) if selected else None,
            "relevance_review": {
                s: sum(1 for l in links if l.relevance == s)
                for s in ("candidate", "reviewed", "approved", "rejected")
            },
        }
    sector = catalog.sectors[sector_id]
    return {
        "sector_id": sector_id,
        "label": sector.label,
        "as_of": as_of,
        "taxonomy_version": catalog.taxonomy.version,
        "profile_status": profile.status,
        "owner": profile.owner,
        "layers": layers,
        "sources": {
            "linked": len(profile.sources),
            "by_status": _count(catalog.sources[l.source_id].status.value for l in profile.sources),
            "rights_unreviewed": sum(
                1 for l in profile.sources if catalog.sources[l.source_id].rights_status == "unreviewed"),
        },
        "known_gaps": list(profile.known_gaps),
        "disclaimer": "Coverage of selected targets only; not a statement of legal completeness.",
    }


def _count(values) -> dict[str, int]:
    out: dict[str, int] = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items()))

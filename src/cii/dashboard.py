"""One self-contained offline HTML page: coverage, RegKG status and source review.

Static HTML, no scripts, no network loads. Every value is escaped.
"""
from __future__ import annotations

from html import escape as h

from . import regkg
from .coverage import sector_coverage
from .planner import build_plan

CSS = """
:root{color-scheme:light dark;--fg:#1a1d21;--mut:#5c6670;--bg:#fff;--line:#d9dee3;--card:#f6f8fa;--bar:#2f6fb0;--warn:#8a5a00}
@media (prefers-color-scheme:dark){:root{--fg:#e6e9ec;--mut:#9aa4ae;--bg:#14171a;--line:#2c3238;--card:#1c2025;--bar:#6aa9e6;--warn:#e0b050}}
body{font:15px/1.5 system-ui,sans-serif;color:var(--fg);background:var(--bg);margin:0;padding:24px;max-width:1100px;margin-inline:auto}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:32px 0 8px}
.sub{color:var(--mut);margin:0 0 16px}.notice{border-left:3px solid var(--warn);background:var(--card);padding:10px 14px;margin:16px 0}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px}
.tile b{display:block;font-size:24px}.tile span{color:var(--mut);font-size:13px}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:left;padding:6px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--mut);font-weight:600;white-space:nowrap}td.n{text-align:right;font-variant-numeric:tabular-nums}
.meter{display:inline-block;width:90px;height:8px;background:var(--line);border-radius:4px;vertical-align:middle;margin-right:6px}
.meter i{display:block;height:100%;background:var(--bar);border-radius:4px}
details{margin:2px 0}summary{cursor:pointer;color:var(--mut)}ul{margin:4px 0;padding-left:18px}
code{font-size:13px}
"""


def _tile(value, label):
    return f"<div class=tile><b>{h(str(value))}</b><span>{h(label)}</span></div>"


def render(catalog, as_of: str, checkout=None, target_states: dict | None = None, sector_ids=None) -> str:
    states = dict(target_states or {})
    if checkout:
        states = {**regkg.target_states(catalog, checkout), **states}
    reports = [sector_coverage(catalog, sid, as_of, states)
               for sid in sorted(catalog.sectors, key=lambda s: catalog.sectors[s].number)
               if sector_ids is None or sid in sector_ids]
    plan = build_plan(catalog, sorted(sector_ids or catalog.profiles), regkg.target_states(catalog, checkout) if checkout else None)
    a = plan["actions"]
    reviewed = sum(1 for p in catalog.profiles.values() for l in p.targets if l.relevance != "candidate")
    verified = sum(1 for s in catalog.sources.values() if s.status.value != "candidate")

    out = [f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
           f"<title>Critical Infrastructure Intelligence: coverage</title><style>{CSS}</style>",
           "<h1>Coverage and evidence status</h1>",
           f"<p class=sub>As of {h(as_of)} · taxonomy {h(catalog.taxonomy.version)} · "
           + (f"RegKG commit <code>{h((checkout.commit() or 'unknown')[:12])}</code>" if checkout
              else "RegKG not consulted") + "</p>",
           "<div class=notice><b>Read this first.</b> Percentages are selected targets on file over selected targets. "
           "They are not the share of a sector's law that is held, and nothing shown is reviewed unless a count says so. "
           "A sector profile is a discovery scope; it never establishes that a rule applies to anyone. "
           "Research and decision support only, not legal advice.</div>",
           "<div class=tiles>",
           _tile(len(reports), "sectors with a profile"),
           _tile(plan["job_count"], f"distinct targets ({plan['target_references']} references)"),
           _tile(a["held"] if checkout else "unknown", "CFR parts on file in RegKG"),
           _tile(a["regkg_ingest"] if checkout else "unknown", "CFR parts not yet ingested"),
           _tile(f"{plan['readiness']['ready']} of {a['fetch']}", "dataset jobs ready to fetch"),
           _tile(f"{verified} of {len(catalog.sources)}", "sources verified by a person"),
           _tile(reviewed, "sector links reviewed"),
           "</div>",
           "<h2>Federal layer by sector</h2><div class=scroll><table><tr><th>Sector<th>Selected<th>On file<th>Share on file"
           "<th>Partial<th>Links reviewed<th>Sources unreviewed<th>Other layers<th>Known gaps</tr>"]
    for r in reports:
        f = r["layers"]["federal"]
        pct = f["percent_complete"] or 0
        other = sum(l["selected_targets"] for k, l in r["layers"].items() if k != "federal")
        links = f["relevance_review"]["reviewed"] + f["relevance_review"]["approved"]
        gaps = "".join(f"<li>{h(g)}</li>" for g in r["known_gaps"])
        out.append(
            f"<tr><td>{h(r['label'])}<td class=n>{f['selected_targets']}<td class=n>{f['by_state']['complete']}"
            f"<td><span class=meter><i style='width:{pct}%'></i></span>{pct}%"
            f"<td class=n>{f['by_state']['partial']}<td class=n>{links} of {f['selected_targets']}"
            f"<td class=n>{r['sources']['rights_unreviewed']} of {r['sources']['linked']}"
            f"<td>{'none selected' if not other else other}"
            f"<td><details><summary>{len(r['known_gaps'])}</summary><ul>{gaps}</ul></details></tr>")
    out.append("</table></div>")

    if checkout:
        rows = regkg.status_report(catalog, checkout)["targets"]
        out.append("<h2>CFR targets and RegKG</h2><div class=scroll><table><tr><th>Citation id<th>State<th>Sections"
                   "<th>Unreviewed candidates<th>Sectors</tr>")
        for t in rows:
            dash = lambda v: "–" if v is None else v
            out.append(f"<tr><td><code>{h(t['canonical_id'])}</code><td>{h(t['state'].replace('_', ' '))}"
                       f"<td class=n>{dash(t['sections'])}<td class=n>{dash(t['candidates_unreviewed'])}"
                       f"<td>{h(', '.join(t['sectors']))}</tr>")
        out.append("</table></div>")

    out.append("<h2>Source review</h2><div class=scroll><table><tr><th>Source<th>Owner<th>Status<th>Access<th>Rights"
               "<th>Hosts<th>Dataset targets</tr>")
    for s in sorted(catalog.sources.values(), key=lambda s: s.source_id):
        n = sum(1 for t in catalog.targets.values() if t.source_id == s.source_id and t.kind == "dataset")
        out.append(f"<tr><td>{h(s.name)}<td>{h(s.owner)}<td>{h(s.status.value)}<td>{h(s.access.replace('_', ' '))}"
                   f"<td>{h(s.rights_status.replace('_', ' '))}<td>{h(', '.join(s.hosts)) or '–'}<td class=n>{n}</tr>")
    out.append("</table></div></html>")
    return "\n".join(out)

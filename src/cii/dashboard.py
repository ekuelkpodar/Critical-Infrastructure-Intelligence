"""One self-contained offline HTML page: the evidence console.

Static HTML and CSS only: no scripts, no network loads, links only to places
on the same page. Every value is escaped. Status is always written in words;
colour only repeats it.
"""
from __future__ import annotations

from html import escape as h

from . import modules, query, regkg, status
from .coverage import sector_coverage
from .ontology import ACTIVE, CORE, HUMAN_ONLY
from .planner import build_plan

CSS = """
:root{color-scheme:light dark;
--bg:#f5f6f8;--surface:#fff;--ink:#16202b;--muted:#5b6876;--line:#dfe3e8;--soft:#eef1f4;
--accent:#1f4e79;--accent-ink:#fff;--band:#13293d;--band-ink:#eaf0f6;--band-mut:#a9bccd;
--ok:#1e6b43;--ok-bg:#e3f3ea;--warn:#7a5200;--warn-bg:#fbefd2;--idle:#4d5965;--idle-bg:#e9edf1;--bad:#8f2a22;--bad-bg:#fae3e0}
@media (prefers-color-scheme:dark){:root{
--bg:#0f1419;--surface:#171d24;--ink:#e4e9ee;--muted:#98a5b3;--line:#2a333d;--soft:#1e262f;
--accent:#7fb3e3;--accent-ink:#0f1419;--band:#0b1016;--band-ink:#e4e9ee;--band-mut:#8fa1b3;
--ok:#7fd3a4;--ok-bg:#173326;--warn:#f0c66b;--warn-bg:#3a2e12;--idle:#aab5c0;--idle-bg:#252e38;--bad:#f19c93;--bad-bg:#3b1c19}}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:64px}
body{margin:0;font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}
.band{background:var(--band);color:var(--band-ink)}
.wrap{max-width:1180px;margin:0 auto;padding:0 24px}
.head{padding-block:28px 22px}.eyebrow{font-size:12px;letter-spacing:.09em;text-transform:uppercase;color:var(--band-mut);margin:0 0 6px}
h1{font-size:28px;line-height:1.2;margin:0 0 10px;font-weight:650;letter-spacing:-.01em}
.meta{display:flex;flex-wrap:wrap;gap:8px;margin:0;padding:0;list-style:none}
.meta li{font-size:13px;color:var(--band-mut);border:1px solid #ffffff26;border-radius:999px;padding:2px 10px}
.meta b{color:var(--band-ink);font-weight:600}
nav{position:sticky;top:0;z-index:2;background:var(--surface);border-bottom:1px solid var(--line)}
nav .wrap{display:flex;gap:4px;overflow-x:auto;padding-top:0;padding-bottom:0}
nav a{display:block;padding:12px 12px;color:var(--muted);text-decoration:none;font-size:14px;font-weight:550;white-space:nowrap;border-bottom:2px solid transparent}
nav a:hover,nav a:focus-visible{color:var(--accent);border-bottom-color:var(--accent);outline:none}
main{padding-block:24px 56px}section{margin:0 0 36px}
h2{font-size:19px;margin:0 0 4px;font-weight:650}h3{font-size:15px;margin:0 0 6px;font-weight:650}
.lede{color:var(--muted);margin:0 0 14px;max-width:78ch}
.notice{background:var(--warn-bg);color:var(--ink);border:1px solid #0000;border-left:4px solid var(--warn);border-radius:8px;padding:12px 16px;margin:0 0 24px}
.notice b{color:var(--warn)}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
.tile{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.tile b{display:block;font-size:26px;line-height:1.15;font-weight:650;font-variant-numeric:tabular-nums}
.tile span{display:block;color:var(--muted);font-size:13px;margin-top:4px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;overflow:hidden}
.pad{padding:16px 18px}.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:left;padding:9px 14px;border-bottom:1px solid var(--line);vertical-align:top}
tr:last-child td{border-bottom:0}
th{background:var(--soft);color:var(--muted);font-weight:600;font-size:12px;letter-spacing:.04em;text-transform:uppercase;white-space:nowrap}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td small{display:block;color:var(--muted);font-size:12.5px}
td.nw{white-space:nowrap}td a{color:var(--accent);text-decoration:none;font-weight:600}td a:hover,td a:focus-visible{text-decoration:underline}
.meter{display:inline-block;width:96px;height:8px;background:var(--idle-bg);border-radius:4px;vertical-align:middle;margin-right:8px;overflow:hidden}
.meter i{display:block;height:100%;background:var(--accent)}
.badge{display:inline-block;font-size:12px;font-weight:600;line-height:1.5;padding:1px 9px;border-radius:999px;white-space:nowrap;background:var(--idle-bg);color:var(--idle)}
.badge.ok{background:var(--ok-bg);color:var(--ok)}.badge.warn{background:var(--warn-bg);color:var(--warn)}.badge.bad{background:var(--bad-bg);color:var(--bad)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:0;padding:0;list-style:none}
.chips li{font:12.5px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--soft);border:1px solid var(--line);border-radius:6px;padding:1px 7px}
.chips li.own{border-color:var(--accent);color:var(--accent)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px;align-items:start}
details.sector{background:var(--surface);border:1px solid var(--line);border-radius:10px;margin:0 0 10px;overflow:hidden}
details.sector>summary{list-style:none;cursor:pointer;display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:13px 18px;font-weight:600}
details.sector>summary::-webkit-details-marker{display:none}
details.sector>summary::before{content:"+";display:inline-block;width:18px;color:var(--muted);font-weight:400}
details.sector[open]>summary::before{content:"\\2212"}
details.sector[open]>summary{border-bottom:1px solid var(--line)}
details.sector>summary:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.sum-r{margin-left:auto;display:flex;gap:8px;align-items:center;font-weight:400;color:var(--muted);font-size:13px}
.kv{display:grid;grid-template-columns:max-content 1fr;gap:4px 16px;margin:0}
.kv dt{color:var(--muted)}.kv dd{margin:0}
details.gaps summary{cursor:pointer;color:var(--accent)}ul.plain{margin:6px 0 0;padding-left:18px}
code{font:13px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.empty{color:var(--muted);padding:16px 18px;margin:0}
footer{color:var(--muted);font-size:13px;border-top:1px solid var(--line);padding:18px 0 40px}
@media (max-width:640px){.wrap{padding:0 14px}h1{font-size:23px}th,td{padding:8px 10px}}
@media print{nav{position:static}details.sector{break-inside:avoid}}
"""

# state or status -> (label, badge class). The label carries the meaning; the class only colours it.
BADGES = {
    "complete": ("on file", "ok"), "partial": ("partly on file", "warn"), "not_held": ("not held", ""),
    "planned": ("not fetched", ""), "attempted": ("attempted", "warn"), "blocked": ("blocked", "bad"),
    "stale": ("stale", "warn"), "verified": ("verified", "ok"), "active": ("active", "ok"),
    "candidate": ("candidate", ""), "approved": ("approved", "ok"), "reviewed": ("reviewed", "ok"),
    "rejected": ("rejected", "bad"), "unreviewed": ("unreviewed", ""), "denied": ("denied", "bad"),
    "metadata_only": ("metadata only", "warn"), "degraded": ("degraded", "warn"),
}


def _badge(key: str, label: str | None = None, cls: str | None = None) -> str:
    text, klass = BADGES.get(key, (key.replace("_", " "), ""))
    klass = klass if cls is None else cls
    return f"<span class='badge {klass}'>{h(label or text)}</span>"


def _tile(value, label) -> str:
    return f"<div class=tile><b>{h(str(value))}</b><span>{h(label)}</span></div>"


def _num(v) -> str:
    return "–" if v is None else f"{v:,}" if isinstance(v, int) else h(str(v))


def _meter(pct) -> str:
    pct = pct or 0
    return f"<span class=meter><i style='width:{pct}%'></i></span>{pct:g}%"


def _held_datasets(catalog, raw) -> dict:
    """target_id -> held copy summary, for dataset targets that have been fetched. Empty without a raw store."""
    if raw is None:
        return {}
    from . import datasets
    from .adapters import ADAPTERS
    out = {}
    for t in catalog.targets.values():
        if t.kind == "dataset" and t.source_id in ADAPTERS:
            copy = datasets.held_copy(catalog, raw, ADAPTERS, t.target_id)
            if copy:
                out[t.target_id] = {"retrieved_at": copy["retrieved_at"], "records": len(copy["records"]),
                                    "run": copy["run"]}
    return out


def render(catalog, as_of: str, checkout=None, target_states: dict | None = None, sector_ids=None,
           raw=None, store=None, fixture_sources=None) -> str:
    states = dict(target_states or {})
    if checkout:
        states = {**regkg.target_states(catalog, checkout), **states}
    mods = modules.load_all()
    order = [sid for sid in sorted(catalog.sectors, key=lambda s: catalog.sectors[s].number)
             if sector_ids is None or sid in sector_ids]
    reports = [sector_coverage(catalog, sid, as_of, states) for sid in order]
    plan = build_plan(catalog, sorted(sector_ids or catalog.profiles),
                      regkg.target_states(catalog, checkout) if checkout else None)
    a = plan["actions"]
    reviewed = sum(1 for p in catalog.profiles.values() for l in p.targets if l.relevance != "candidate")
    in_scope_targets = {l.target_id for sid in order for l in catalog.profiles[sid].targets}
    held = {t: c for t, c in _held_datasets(catalog, raw).items() if t in in_scope_targets}
    in_scope_sources = ({l.source_id for sid in order for l in catalog.profiles[sid].sources}
                        | {catalog.targets[t].source_id for t in in_scope_targets})
    scoped = [s for s in catalog.sources.values() if sector_ids is None or s.source_id in in_scope_sources]
    verified = sum(1 for s in scoped if s.status.value != "candidate")
    one = len(order) == 1
    title = f"{catalog.sectors[order[0]].label} Intelligence" if one else "Critical Infrastructure Intelligence"
    served = {s: m for m in mods.values() for s in m.sector_ids}
    from .adapters import ADAPTERS
    stand = {x["sector_id"]: x for x in status.report(catalog, ADAPTERS, order, fixture_sources=fixture_sources,
                                                      raw=raw, store=store)["sectors"]}

    nav = [("overview", "Overview"), ("sectors", "Sectors"), ("datasets", "Datasets"), ("evidence", "Evidence"),
           ("modules", "Modules"), ("law", "Law"), ("sources", "Sources")]
    o = [f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
         f"<title>{h(title)}: evidence console</title><style>{CSS}</style>",
         "<header class=band><div class='wrap head'>",
         f"<p class=eyebrow>{'Sector application' if one else 'Applied Insight'} · evidence console</p>",
         f"<h1>{h(title)}</h1><ul class=meta>",
         f"<li>As of <b>{h(as_of)}</b></li><li>Taxonomy <b>{h(catalog.taxonomy.version)}</b></li>",
         (f"<li>RegKG commit <b>{h((checkout.commit() or 'unknown')[:12])}</b></li>" if checkout
          else "<li>RegKG not consulted</li>"),
         f"<li><b>{len(order)}</b> of {len(catalog.sectors)} sectors shown</li>",
         "</ul></div></header>",
         "<nav aria-label=Sections><div class=wrap>" + "".join(f"<a href='#{k}'>{h(v)}</a>" for k, v in nav) + "</div></nav>",
         "<main class=wrap>",
         "<div class=notice><b>Read this first.</b> Percentages are selected targets on file over selected targets. "
         "They are not the share of a sector's law that is held, and nothing shown is reviewed unless a count says so. "
         "A sector profile is a discovery scope; it never establishes that a rule applies to anyone. "
         "Research and decision support only, not legal advice.</div>"]

    # ---- overview -------------------------------------------------------
    o += ["<section id=overview><h2>Overview</h2>",
          "<p class=lede>What is selected, what is on file, and how much a person has checked.</p><div class=tiles>",
          _tile(len(reports), "sectors with a profile"),
          _tile(plan["job_count"], f"distinct targets ({plan['target_references']} references)"),
          _tile(a["held"] if checkout else "unknown", "CFR parts on file in RegKG"),
          _tile(a["regkg_ingest"] if checkout else "unknown", "CFR parts not yet ingested"),
          _tile(f"{plan['readiness']['ready']} of {a['fetch']}", "dataset jobs ready to fetch"),
          _tile(f"{len(held)} of {a['fetch']}" if raw is not None else "unknown", "datasets fetched"),
          _tile(f"{verified} of {len(scoped)}", "sources verified by a person"),
          _tile(reviewed, "sector links reviewed"),
          "</div></section>"]

    # ---- sectors --------------------------------------------------------
    o += ["<section id=sectors><h2>Sectors</h2>",
          "<p class=lede>Federal layer only"
          + (". " if any(l["selected_targets"] for r in reports for k, l in r["layers"].items() if k != "federal")
             else ": no state, tribal, territorial or local target is selected in any sector shown. ")
          + "Open a sector for its targets.</p>",
          "<div class=card><div class=scroll><table><tr><th>Sector<th class=n>Selected<th class=n>On file<th>Share on file"
          "<th class=n>Partial<th class=n>Links reviewed<th class=n>Sources unreviewed<th>Module<th>Product maturity<th>Known gaps</tr>"]
    for r in reports:
        f = r["layers"]["federal"]
        links = f["relevance_review"]["reviewed"] + f["relevance_review"]["approved"]
        gaps = "".join(f"<li>{h(g)}</li>" for g in r["known_gaps"])
        mod = served.get(r["sector_id"])
        o.append(
            f"<tr><td><a href='#s-{h(r['sector_id'])}'>{h(r['label'])}</a><td class=n>{f['selected_targets']}"
            f"<td class=n>{f['by_state']['complete']}<td class=nw>{_meter(f['percent_complete'])}"
            f"<td class=n>{f['by_state']['partial']}<td class=n>{links} of {f['selected_targets']}"
            f"<td class=n>{r['sources']['rights_unreviewed']} of {r['sources']['linked']}"
            f"<td>{_badge('ok', 'module v' + mod.version, 'ok') if mod else _badge('none', 'profile only')}"
            f"<td>{_badge('m', stand[r['sector_id']]['maturity'], 'ok' if mod else None)}"
            f"<td><details class=gaps><summary>{len(r['known_gaps'])}</summary><ul class=plain>{gaps}</ul></details></tr>")
    o.append("</table></div></div><div style='height:14px'></div>")

    for r in reports:
        sid = r["sector_id"]
        prof, mod = catalog.profiles[sid], served.get(sid)
        f = r["layers"]["federal"]
        o.append(f"<details class=sector id='s-{h(sid)}'{' open' if one else ''}><summary>{h(r['label'])}"
                 f"<span class=sum-r>{f['by_state']['complete']} of {f['selected_targets']} on file "
                 f"{_badge(prof.status)}</span></summary><div class=pad>")
        o.append(f"<dl class=kv><dt>Scope<dd>{h(prof.scope)}<dt>Subsectors<dd>"
                 + (h(", ".join(s.label for s in prof.subsectors)) or "none listed")
                 + "<dt>Module<dd>" + (h(mod.summary) if mod else "None yet. This sector has a profile only.")
                 + "</dl>")
        st_ = stand[sid]
        o.append("<p class=lede>Product maturity, worked out from the code and the data this page was given. "
                 "It is separate from how many targets are on file.</p><table><tr><th>Level<th>Meaning<th>State<th>Evidence</tr>"
                 + "".join(f"<tr><td>{h(l['level'])}<td>{h(l['meaning'])}<td>"
                           f"{_badge('lv', l['state'], 'ok' if l['state'] == 'met' else 'warn' if l['state'] == 'not measured' else None)}"
                           f"<td>{h(l['evidence'])}</tr>" for l in st_["levels"]) + "</table>")
        o.append("<p class=lede>Shared capabilities: " + " ".join(
            _badge("cap", c["label"] + (": on" if c["enabled"] else ": off"), "ok" if c["enabled"] else None)
            for c in st_["capabilities"]) + "</p>")
        if mod and mod.analytics:
            o.append("<p class=lede>This sector's stored questions. Counts are of the records held"
                     + (", from reviewed evidence and, shown apart, from unreviewed candidates.</p>" if store is not None
                        else "; no evidence store was given, so none is answered here.</p>")
                     + "<table><tr><th>Question<th>Rests on<th class=n>Reviewed<th class=n>Unreviewed candidates<th>Top of the candidate count<th>Read this as</tr>")
            for an in mod.analytics:
                rev = cand = top = "not measured"
                if store is not None:
                    rev = query.find(store, an.kind, an.where, an.follow, query.REVIEWED, 1, an.count_by, sources=an.sources)["matched"]
                    out = query.find(store, an.kind, an.where, an.follow, query.STATUSES, 1, an.count_by, sources=an.sources)
                    cand = f"{out['matched']:,}"
                    top = "; ".join(f"{c.get('label') or c.get('value') or 'nothing recorded'}: {c['entities']:,}"
                                    for c in (out["counts"] or [])[:3]) or "-"
                o.append(f"<tr><td>{h(an.title)}<td>{h(', '.join(an.sources))}<td class=n>{h(str(rev))}"
                         f"<td class=n>{h(str(cand))}<td>{h(top)}<td>{h(an.caveat)}</tr>")
            o.append("</table>")
        o.append("</div><div class=scroll><table><tr><th>Target<th>Kind<th>Priority<th>State<th>Detail<th>Relevance</tr>")
        for link in sorted(prof.targets, key=lambda l: (l.priority, l.target_id)):
            t = catalog.targets[link.target_id]
            st = states.get(t.target_id, {})
            if t.kind == "dataset":
                copy = held.get(t.target_id)
                src = catalog.sources[t.source_id]
                if copy:
                    state, detail = _badge("complete", "fetched", "ok"), f"{copy['records']:,} records, {copy['retrieved_at'][:10]}"
                elif src.status.value == "candidate" and src.rights_status == "approved":
                    state, detail = _badge("planned", "endpoint not verified", "warn"), src.name
                elif src.status.value == "candidate":
                    state, detail = _badge("planned", "source not approved"), src.name
                else:
                    state, detail = _badge("planned", "approved, not fetched", "warn"), src.name
            else:
                key = st.get("state") or ("not_held" if checkout else "planned")
                state = _badge(key) if checkout else _badge("planned", "unknown")
                rk = st.get("regkg") or {}
                detail = (f"{rk['sections']:,} sections, {rk['candidates_unreviewed']:,} unreviewed candidates"
                          if rk else ("RegKG not consulted" if not checkout else "not in RegKG"))
            o.append(f"<tr><td>{h(t.label)}<small><code>{h(t.target_id)}</code></small><td>{h(t.kind.replace('_', ' '))}"
                     f"<td class=n>{link.priority}<td>{state}<td>{h(detail)}<td>{_badge(link.relevance)}</tr>")
        o.append("</table></div></details>")
    o.append("</section>")

    # ---- datasets -------------------------------------------------------
    o += ["<section id=datasets><h2>Datasets</h2>",
          "<p class=lede>Only sources a person has approved are fetched. A fetched copy is a dated observation of "
          "the source, and may be a sample.</p><div class=card><div class=scroll><table>"
          "<tr><th>Dataset<th>Source<th>Source status<th>Adapter<th>Held copy<th>Sectors</tr>"]
    ds = sorted((catalog.targets[t] for t in in_scope_targets if catalog.targets[t].kind == "dataset"),
                key=lambda t: (t.target_id not in held, catalog.sources[t.source_id].status.value == "candidate", t.target_id))
    for t in ds:
        src = catalog.sources[t.source_id]
        copy = held.get(t.target_id)
        users = sorted(sid for sid in order if any(l.target_id == t.target_id for l in catalog.profiles[sid].targets))
        held_cell = (f"{copy['records']:,} records<small>fetched {h(copy['retrieved_at'][:10])}, run {copy['run']}</small>"
                     if copy else ("not looked at" if raw is None else "none"))
        o.append(f"<tr><td>{h(t.label)}<small><code>{h(t.target_id)}</code></small><td>{h(src.name)}"
                 f"<td>{_badge(src.status.value)}{' ' + _badge('warn', 'research use only', 'warn') if src.use_limit else ''}"
                 f"<td>{_badge('ok', 'implemented', 'ok') if src.adapter_status == 'implemented' else _badge('none', 'none')}"
                 f"<td>{held_cell}<td>{h(', '.join(users))}</tr>")
    o.append("</table></div></div></section>")

    # ---- evidence -------------------------------------------------------
    o.append("<section id=evidence><h2>Evidence and review</h2>")
    if store is None:
        o.append("<p class=lede>Assertions carry a source, the artifact they came from and a review status. "
                 "Approval needs three different people.</p><div class=card><p class=empty>No evidence store was "
                 "given, so counts are not shown. That is not the same as zero.</p></div>")
    else:
        by_status = dict(store.db.execute("SELECT status, COUNT(*) FROM assertion_status GROUP BY 1").fetchall())
        kinds = store.db.execute("SELECT kind, COUNT(*) FROM entity GROUP BY 1 ORDER BY 2 DESC, 1").fetchall()
        by_source = store.db.execute("SELECT source_id, COUNT(*) FROM assertion GROUP BY 1 ORDER BY 2 DESC, 1").fetchall()
        total = sum(by_status.values())
        checked = by_status.get("reviewed", 0) + by_status.get("approved", 0)
        o += ["<p class=lede>Everything loaded from a dataset starts as a candidate. Unreviewed items are hidden "
              "from the graph and the API by default. This store is shared by all sectors.</p><div class=tiles>",
              _tile(f"{total:,}", "assertions in the store"),
              _tile(f"{by_status.get('candidate', 0):,}", "candidates awaiting review"),
              _tile(f"{checked:,}", "reviewed or approved"),
              _tile(f"{sum(n for _, n in kinds):,}", "entities"), "</div><div style='height:12px'></div><div class=grid>",
              "<div class=card><div class=scroll><table><tr><th>Entity kind<th>Owner<th class=n>Entities</tr>"
              + "".join(f"<tr><td>{h(k)}<td>{h(ACTIVE.kinds.get(k, 'unknown'))}<td class=n>{n:,}</tr>" for k, n in kinds)
              + ("" if kinds else "<tr><td>none<td>–<td class=n>0</tr>") + "</table></div></div>",
              "<div class=card><div class=scroll><table><tr><th>Assertions by source<th class=n>Count</tr>"
              + "".join(f"<tr><td>{h(catalog.sources[s].name if s in catalog.sources else s)}<td class=n>{n:,}</tr>"
                        for s, n in by_source)
              + ("" if by_source else "<tr><td>none<td class=n>0</tr>") + "</table></div></div></div>"]
    o.append("</section>")

    # ---- modules and vocabulary ----------------------------------------
    shown = [m for m in mods.values() if m.kind == "engine" or set(m.sector_ids) & set(order)]
    o += ["<section id=modules><h2>Modules and vocabulary</h2>",
          "<p class=lede>A sector module serves one sector; an engine serves all. Each adds terms of its own to a "
          "shared core and never redefines it. No term states that a rule applies to anyone.</p>",
          "<div class=card><div class=scroll><table><tr><th>Module<th>Kind<th>Serves<th>Adds<th>Datasets bound<th>Summary</tr>"]
    for m in sorted(shown, key=lambda m: (m.kind != "sector", m.module_id)):
        d = m.describe()
        adds = d["adds_kinds"] + d["adds_predicates"] + [w + " (widened)" for w in d["widens"]]
        o.append(f"<tr><td><code>{h(m.module_id)}</code> <small>version {h(m.version)}, interface {h(m.interface)}</small>"
                 f"<td>{h(m.kind)}<td>{h(', '.join(catalog.sectors[s].label for s in m.sector_ids if s in catalog.sectors)) or 'all sectors'}"
                 f"<td>{h(', '.join(adds)) or 'nothing; uses the core'}<td>{h(', '.join(d['datasets'])) or 'none'}"
                 f"<td>{h(m.summary)}</tr>")
    missing = [catalog.sectors[s].label for s in order if s not in served]
    o.append("</table></div></div>")
    if missing:
        o.append(f"<p class=lede style='margin-top:10px'>{len(missing)} of {len(order)} sectors shown have no module "
                 f"yet: {h(', '.join(missing))}.</p>")
    o.append("<div style='height:12px'></div><div class=grid><div class='card pad'><h3>Entity kinds</h3><ul class=chips>")
    for k, owner in sorted(ACTIVE.kinds.items(), key=lambda kv: (kv[1] != CORE, kv[0])):
        o.append(f"<li{'' if owner == CORE else ' class=own'}>{h(k)}{'' if owner == CORE else ' · ' + h(owner)}</li>")
    o.append("</ul></div><div class='card pad'><h3>Relationships</h3><ul class=chips>")
    for p in sorted(ACTIVE.predicates, key=lambda p: (ACTIVE.predicate_owner[p] != CORE, p)):
        owner = ACTIVE.predicate_owner[p]
        tag = " · person only" if p in HUMAN_ONLY else ("" if owner == CORE else " · " + owner)
        o.append(f"<li{'' if owner == CORE else ' class=own'}>{h(p)}{h(tag)}</li>")
    o.append("</ul></div></div></section>")

    # ---- law ------------------------------------------------------------
    o.append("<section id=law><h2>Law</h2>")
    if checkout:
        rows = [t for t in regkg.status_report(catalog, checkout)["targets"] if t["target_id"] in in_scope_targets]
        o.append("<p class=lede>Legal text is held by RegKG and read here, never copied. \"On file\" counts records; "
                 "no provision or candidate is reviewed.</p><div class=card><div class=scroll><table>"
                 "<tr><th>Citation id<th>State<th class=n>Sections<th class=n>Unreviewed candidates<th>Sectors</tr>")
        for t in rows:
            o.append(f"<tr><td><code>{h(t['canonical_id'])}</code><td>{_badge(t['state'])}"
                     f"<td class=n>{_num(t['sections'])}<td class=n>{_num(t['candidates_unreviewed'])}"
                     f"<td>{h(', '.join(s for s in t['sectors'] if s in order))}</tr>")
        o.append("</table></div></div>")
    else:
        o.append("<p class=lede>Legal text is held by RegKG and read here, never copied.</p><div class=card>"
                 "<p class=empty>RegKG was not consulted for this page, so the state of each CFR target is unknown.</p></div>")
    o.append("</section>")

    # ---- sources --------------------------------------------------------
    srcs = sorted(scoped, key=lambda s: (s.status.value == "candidate", s.rights_status == "unreviewed", s.name.lower()))
    o += ["<section id=sources><h2>Sources</h2>",
          "<p class=lede>A source is used only after a person verifies its endpoint and approves its terms. "
          "Approved rights without a verified endpoint cannot be fetched.</p>",
          "<div class=card><div class=scroll><table><tr><th>Source<th>Owner<th>Status<th>Rights<th>Access<th>Hosts"
          "<th class=n>Dataset targets</tr>"]
    for s in srcs:
        n = sum(1 for t in catalog.targets.values() if t.source_id == s.source_id and t.kind == "dataset")
        limit = f"<small>{h(s.use_limit)}</small>" if s.use_limit else ""
        o.append(f"<tr><td>{h(s.name)}<td>{h(s.owner)}<td>{_badge(s.status.value)}"
                 f"<td>{_badge(s.rights_status)}{limit}<td>{h(s.access.replace('_', ' '))}"
                 f"<td>{h(', '.join(s.hosts)) or '–'}<td class=n>{n}</tr>")
    o += ["</table></div></div></section>", "</main>",
          "<footer><div class=wrap>Generated offline from the catalog"
          + (", a RegKG checkout" if checkout else "") + (", the raw store" if raw is not None else "")
          + (" and the evidence store" if store is not None else "")
          + ". Public and permitted sources only. Not legal advice or a compliance determination."
          + "".join(f"<br>{h(n)}" for n in sorted({s.notice for s in catalog.sources.values()
                                                   if s.notice and s.status.value != "candidate"}))
          + "</div></footer></html>"]
    return "\n".join(o)

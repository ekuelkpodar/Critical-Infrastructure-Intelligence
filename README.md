# Critical Infrastructure Intelligence

An evidence-first intelligence layer across the 16 U.S. critical infrastructure
sectors: versioned law, public data sources, facilities, dependencies and
events, connected with provenance and human review.

It helps analysts answer: what changed, what might be affected, what evidence
supports the link, what is still unknown, and what to review next.

**This is research and decision support. It is not legal advice or a
compliance determination.**

## Status

Early prototype. What exists today:

| Piece | State |
| --- | --- |
| 16-sector taxonomy with stable IDs | done |
| 16 sector profiles, 59 sources, 74 targets | written, **all unreviewed candidates** |
| Catalog validation | done |
| Deterministic offline planner (`sector-plan --dry-run`) | done |
| Coverage report with explicit denominators | done |
| Append-only evidence store with three-actor review | done; holds only unreviewed candidates where datasets have been loaded locally (no store is committed) |
| Three-valued assessment engine | done, ships with no real rules |
| RegKG bridge: shared IDs, read-only corpus and store reader, 50-industry map | done |
| Dataset collector: allowlist, caps, hashed raw store, manifest, resume, refresh | done; adapters for CISA KEV and openFDA enforcement (both run live), EPA FRS, EPA ECHO and NVD (all five run live; FRS and ECHO read EPA's national bulk files) EPA SDWIS, FDIC BankFind, CMS hospitals and BTS aviation facilities Census County Business Patterns and OpenFEMA (all six run live) and EIA (waiting for a key); fourteen sources verified, the rest blocked |
| Source review packets with quoted terms | written for 6 sources; 3 unreadable; [docs/source-review](docs/source-review/README.md) |
| Graph vocabulary, entity registry, bounded neighbourhood query | done |
| Chemical module loader (facility, process, chemical, permit, enforcement, release, supplier) | done; EPA FRS is fetched and loaded as a pilot sample (196 Delaware facilities the TRI system links to: identity plus the NAICS and SIC codes EPA program systems list for them); EPA ECHO adds EPA's inspection and enforcement summary figures for 52 of them, and 722 federal enforcement cases naming Delaware facilities, each with its stages and EPA's recorded outcome; process, chemical, permit, enforcement and release records are still synthetic only |
| Universal ontology with module-owned extensions; standard sector/engine module interface | done; modules for chem, health, energy, it, water, fin, trans, crit-mfg, comm-fac, emerg, nuclear, dib, gov-fac, dams, food-ag and comms, and cyber and economic engines ([docs/architecture](docs/architecture/README.md)) |
| Information Technology sector | done on the cyber engine's data: it binds no source, consumes KEV and NVD, adds a CPE name schema and five analytics ([docs/sectors/it.md](docs/sectors/it.md)) |
| Water and Wastewater sector | done for the drinking-water inventory: EPA SDWIS fetched and loaded as a pilot (1,362 Delaware systems, newest quarter); contacts, violations and system-to-system links are not read ([docs/sectors/water.md](docs/sectors/water.md)) |
| Financial Services sector | done for FDIC-insured institutions: FDIC BankFind fetched and loaded as a pilot (99 institutions with a Delaware main office); reported figures only, never a rating or advice ([docs/sectors/fin.md](docs/sectors/fin.md)) |
| Transportation sector | done for public-use aviation facilities: BTS NTAD fetched and loaded as a pilot (11 Delaware facilities); FAA's codes only, no positions or contacts ([docs/sectors/trans.md](docs/sectors/trans.md)) |
| Economic engine and Critical Manufacturing sector | done as a pilot: Census County Business Patterns fetched (103 Delaware industry cells); the sector reads its four industries from the engine and binds no source ([docs/sectors/crit-mfg.md](docs/sectors/crit-mfg.md)) |
| Food and Agriculture sector | done as a pilot on the economic engine's cells: eight industry groups from food manufacturing to food service; no farm figures, because the source leaves farms out; binds no source ([docs/sectors/food-ag.md](docs/sectors/food-ag.md)) |
| Communications sector | done as a pilot on the economic engine's cells: telecommunications, broadcasting and the information sector; the kinds of network cannot be told apart. Also binds the FCC's June 2021 fixed broadband area table, national and state rows only: population by number of providers, old and overstated by the source's own method ([docs/sectors/comms.md](docs/sectors/comms.md)) |
| Commercial Facilities sector | done as a pilot on the economic engine's cells: six industry groups, each stated to be broader than the sector; binds no source ([docs/sectors/comm-fac.md](docs/sectors/comm-fac.md)) |
| Emergency Services sector | done for federal disaster declarations: OpenFEMA fetched and loaded as a pilot (26 Delaware declarations); describes no responder or service ([docs/sectors/emerg.md](docs/sectors/emerg.md)) |
| Nuclear Reactors, Materials, and Waste sector | done for licensed power reactor units only: the NRC's list fetched and loaded whole (95 units), since Delaware has none; a list of licences, with no positions, findings, fuel or security detail ([docs/sectors/nuclear.md](docs/sectors/nuclear.md)) |
| Defense Industrial Base sector | done for totals only: Department of Defense obligations for fiscal year 2025 from USAspending (agency, award category, sub-agency, and contracts by NAICS industry code for the whole country: 927 codes), held by the economic engine; no award, recipient or contractor is read ([docs/sectors/dib.md](docs/sectors/dib.md)) |
| Government Facilities sector | done for counts only: how many assets GSA's inventory lists in each state or territory, by owned-or-leased indicator and asset type (109 groups), counted by GSA's own data service; no building, address or position is requested or held ([docs/sectors/gov-fac.md](docs/sectors/gov-fac.md)) |
| Dams sector | done for summary counts only: how many dam systems the National Inventory of Dams lists for the nation and Delaware, by primary purpose, owner category, dam type and period completed (94 counts); no single dam, position, hazard class, condition or emergency-plan status is requested or read ([docs/sectors/dams.md](docs/sectors/dams.md)) |
| Sector analytics: each module's own questions as stored queries (`cii analytics`, `/v2/sectors/{id}/analytics`) | done for chem (5), health (7), it (5), water (5), fin (5), trans (5), crit-mfg (5), comm-fac (6), emerg (5), nuclear (4), dib (10), gov-fac (4), dams (5), food-ag (8), comms (8), energy (1); answered from reviewed evidence only by default |
| Product maturity M0 to M7 and capability flags per sector, worked out from code and data (`cii status`, `/v2/capabilities`) | done; all 16 sectors at M3 from the code alone ([docs/SECTOR_MATRIX.md](docs/SECTOR_MATRIX.md)) |
| One-sector deployments (`cii serve --sector`, `cii dashboard --sector`) | done for the read-only API and coverage page; no auth, loopback only |
| Changes report: observed CFR changes, candidate documents, sectors to look, evidence packet | done; runs on RegKG's committed records, and with `--raw` on fetched datasets (KEV entries and openFDA recall reports dated in the window) |
| Dataset loader: fetched records become entities and candidate assertions citing the raw artifact | done for CISA KEV and openFDA; nothing loaded is reviewed |
| Review queue and decision commands | done |
| Query: entities whose recorded facts meet conditions, across sources, with citations (`cii find`, `/v2/find`) | done; reviewed evidence only by default, so it answers nothing until something is reviewed; candidates on request, labelled |
| Evaluation: gold questions and a citation audit (`cii evaluate`) | done on a synthetic gold set, run in CI; no reviewed gold set over real data |
| Local read-only `/v2` API (loopback, no auth) | done |
| Evidence console: one offline page (no scripts) with sectors, datasets, evidence counts, modules, law and sources; one-sector view | done (`cii dashboard`) |
| Search, product API with authentication and tenant isolation, analyst UI, evaluation benchmark | **not started** |
| Two of the 16 sector modules | **not started**: each waits for a source decision; see [docs/SECTOR_MATRIX.md](docs/SECTOR_MATRIX.md) and [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md) |
| Supply-chain, scientific, systemic-risk and agent engines | **not started**; planned in [docs/architecture/BACKLOG.md](docs/architecture/BACKLOG.md) |

Legal text lives in [RegKG](https://github.com/ekuelkpodar/Regulatory-Intelligence-Knowledge-Graph),
which this platform reads and never writes (ADR 0002). RegKG's default
branch holds 23 of the 45 CFR targets selected here, and 44 once its pull
request 9 is merged; none is reviewed.

This repository fetches datasets only from sources the owner has approved:
CISA KEV, openFDA, NVD and EIA (EIA has not been fetched; it needs a key), and
EPA FRS and EPA ECHO for research use only. Two more EPA sources (TRI, RMP)
have rights approved for research use but no confirmed endpoint. The other 49
sources are unapproved, so their jobs report
`needs_source_review`. Fetched data stays in a local raw store and is not
committed.

See [docs/PLAN.md](docs/PLAN.md) for the roadmap and
[docs/REGKG_BASELINE.md](docs/REGKG_BASELINE.md) for the audit of RegKG.

## Use

```
pip install -e ".[dev]"
cii validate
cii list-sectors
cii sources
cii sector-plan --dry-run --pilot        # the six rank-1 sectors
cii sector-plan --dry-run --all --json
cii sector-coverage --all

# with a RegKG checkout
export CII_REGKG_DIR=/path/to/Regulatory-Intelligence-Knowledge-Graph
cii regkg-status                         # which CFR targets RegKG holds
cii regkg-status --store var/all/canonical.sqlite   # plus assertion counts, read-only
cii legacy-map                           # 50 industries -> 16 sectors
cii sector-coverage --all                # now reflects RegKG's records
cii changes --since 2025-01-01 --pilot   # what changed, and which sectors might need to look
cii changes --since 2025-01-01 chem --packet packet.json   # hash-stamped evidence packet
cii modules                                                # sector and engine modules and what each adds
cii serve --sector chem                                    # one sector application (read-only, loopback)
cii dashboard --out console.html --raw var/raw --db var/cii.sqlite   # the evidence console, all sectors
cii evaluate                              # score the gold questions on the synthetic corpus
cii evaluate --audit --db var/cii.sqlite --raw var/raw   # re-check a store's citations against what was fetched
cii find vulnerability --db var/cii.sqlite --include-candidates \
  --where 'nvd_cvss_as_published.baseSeverity=CRITICAL' --follow AFFECTS --follow PRODUCED_BY --count-by related
cii find facility --db var/cii.sqlite --include-candidates \
  --where 'naics_code_as_listed.code^=325' --where 'echo_compliance_status_as_reported~=Violation'
cii status --all --raw var/raw --db var/cii.sqlite        # each sector's product maturity, with the evidence
cii analytics it                                           # the IT sector's stored questions
cii analytics it exploited-critical-by-vendor --db var/cii.sqlite --include-candidates
cii dashboard --out chem.html --sector chem                # the same page for one sector
cii collect ds-cisa-kev --live --raw var/raw                # fetch an approved dataset
cii load ds-cisa-kev --raw var/raw --db var/cii.sqlite     # unreviewed entities and candidate assertions
cii changes --since 2026-11-20 it health --raw var/raw     # CFR changes plus what is new in the datasets
cii dashboard --out coverage.html        # self-contained offline page
cii serve                                # local read-only API, see docs/API.md
pytest
```

All commands are offline. Add `--json` for machine-readable output.

## Layout

```
src/cii/data/taxonomy.yaml     16 sectors (permanent sector_id values)
src/cii/data/sources.yaml      source and rights registry (future fetch allowlist)
src/cii/data/targets.yaml      canonical instruments and datasets, shared across sectors
src/cii/data/profiles/*.yaml   one discovery-scope profile per sector
src/cii/catalog.py             loading and cross-file validation
src/cii/planner.py             deduplicated dry-run plan with a reproducible hash
src/cii/coverage.py            coverage records and L0-L7 maturity
src/cii/store.py               append-only assertions, review events, target states
src/cii/assess.py              applicable / not_applicable / unknown with a trace
src/cii/regkg.py               read-only bridge to RegKG
src/cii/raw.py                 immutable content-addressed raw store and manifest
src/cii/collect.py             gated, bounded dataset collection
src/cii/graph.py               edge vocabulary, entities, neighbourhood, facts
src/cii/chem.py                chemical-sector record schema and loader
src/cii/changes.py             observed changes, candidate documents and evidence packets
src/cii/datasets.py            held dataset copies -> candidate assertions, and what is new in them
src/cii/ontology.py            universal vocabulary and module-owned extensions
src/cii/modules.py             the sector/engine module interface and registry
src/cii/sectors/               sector modules: chem (reference), health, energy
src/cii/engines/               engine modules: cyber
src/cii/adapters/              dataset adapters (CISA KEV)
src/cii/api.py                 local read-only /v2 API
src/cii/dashboard.py           offline coverage page
src/cii/data/industry_map.yaml RegKG's 50 industries mapped to sectors
```

## Ground rules

- A sector profile is a discovery scope. Sector membership, a NAICS code or a
  target link never establishes that a rule applies to anyone.
- One canonical record per legal instrument or dataset, shared across sectors.
- Every assertion carries its source, artifact, evidence and dates. The
  proposer, reviewer and approver must be three different actors; nothing is
  approved automatically. With one person on the project, nothing is approved.
- Missing or conflicting facts produce `unknown`, never a guess.
- Coverage is complete selected targets over selected targets. Counting
  profiles or planned jobs is not coverage.
- Public, permitted sources only. No PCII, CUI, classified or sensitive
  facility data.

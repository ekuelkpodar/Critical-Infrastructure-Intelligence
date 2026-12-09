# Repository audit (2026-12-07)

Done before any architectural change. Figures were measured, not copied from
earlier documents.

## What exists

| Area | Where | State |
| --- | --- | --- |
| 16-sector taxonomy, stable ids | `data/taxonomy.yaml`, ADR 0001 | Working. Ids unchanged by this work |
| Profiles, sources, targets | `data/` | 16 profiles, 57 sources, 70 targets (45 CFR, 25 datasets). 3 sources approved by the owner; every profile link is an unreviewed candidate |
| Catalog validation, planner, coverage | `catalog`, `planner`, `coverage` | Working, offline, deterministic |
| Evidence store and review | `store` | Working. Append-only, three-actor rule. Nothing has ever been reviewed |
| Assessment engine | `assess` | Working. Ships with no real rule |
| Graph | `graph`, `ontology` | Working. Bounded traversal; unreviewed edges hidden by default |
| RegKG integration | `regkg`, ADR 0002 | Working, read-only, pinned by commit |
| Dataset collection | `collect`, `raw`, `adapters` | Working. 6 adapters; KEV, openFDA, EPA FRS, EPA ECHO and NVD run live; EIA never run |
| Dataset loading and changes | `datasets`, `changes` | Working for KEV and openFDA on real data; EIA on synthetic rows only |
| API and coverage page | `api`, `dashboard` | Working. Read-only, loopback only, no authentication |
| CLI | `cli` | 20 commands; the 15 that existed are kept; `modules`, `evaluate`, `find`, `status` and `analytics` are new |
| Continuous integration | `.github/workflows/tests.yml` | Runs on push; recent runs succeeded |

## Inconsistencies found, and what was done

| # | Document said | Reality | Action |
| --- | --- | --- | --- |
| 1 | README: "This repository has fetched nothing itself, and no source's terms have been confirmed" | Three sources approved; KEV and openFDA fetched live | Corrected |
| 2 | README: "every planned job reports `needs_source_review`" | 3 jobs are ready | Corrected |
| 3 | README: "Real dataset adapters ... not started" | Three adapters exist | Corrected; the row now lists what is really not started |
| 4 | README: evidence store "not yet populated" | Populated locally with candidates when datasets are loaded; no store is committed | Reworded |
| 5 | README and PLAN: "RegKG holds 23 of 45 CFR targets" | True of RegKG's default branch; 44 on its unmerged pull request 9 | Both figures stated |
| 6 | PLAN phase 3: "Operational datasets: not started" | Started: 3 of 25 dataset targets have an adapter | Corrected |
| 7 | CLI: "collection adapters are not implemented yet" | They are; `sector-plan` itself stays a dry run | Message corrected |
| 8 | Graph vocabulary held `vulnerability` and `recall` as if every sector shared them | They belong to cyber and health | Moved to module-owned extensions; behaviour unchanged |
| 9 | "Chemical prototype" lived beside core files | It is a sector module | Moved to `cii/sectors/chem.py`; old import path kept and tested |

## Things that are true and easy to misread

- **Coverage is not review.** "44 of 45 targets held" counts files on record.
  No provision, link, date or candidate in either repository is reviewed.
- **The text of 21 CFR parts is not in the owner's RegKG store** (they were
  loaded in a temporary container; only records are committed).
- **openFDA data is a 300-record sample**, not the recall list.
- **EIA field names are unconfirmed.** The adapter and the energy module are
  tested on synthetic rows only.
- **Sector scoping is not security.** There is no authentication,
  authorization or tenant isolation anywhere.
- **Fetched data and the evidence store are local files**, git-ignored. A
  new container starts with neither.
- **One person.** The review rule needs three distinct people for
  `approved`; with one, nothing can be approved (ADR 0002).

## The ten objectives against the repository

| # | Objective | Today |
| --- | --- | --- |
| 1 | Preserve what exists | Done: 121 earlier tests pass unchanged except where a fact changed; ids, stores, registries and CLI kept |
| 2 | Audit before changing | This document |
| 3 | Resolve inconsistencies | The nine above |
| 4 | Universal ontology with extensions | Done (`cii.ontology`), 14 core kinds, 19 core predicates, 3 extensions |
| 5 | Standard sector module interface | Done, version 1 (`cii.modules`) |
| 6 | Reusable engines | Knowledge graph and regulatory intelligence exist in the core; defensive cyber exists as the first engine module. Supply chain, economics, scientific, systemic risk, agentic AI: **not built** |
| 7 | External repositories through versioned interfaces | RegKG only. No other repository has been read or integrated |
| 8 | Independent sector dashboards, apps, deployments | Read-only API and coverage page can be scoped to a sector. No per-sector application beyond that |
| 9 | Cross-sector reasoning, evidence, temporal analytics | Evidence-backed and dated assertions exist; the changes report is the only temporal analysis. No cross-sector reasoning |
| 10 | Authentication, authorization, provenance, review, evaluation, tenant isolation | Provenance and review exist. Evaluation: a harness with a synthetic gold set and a citation audit; no reviewed gold set. Authentication, authorization and tenant isolation: **not built** |

## External repositories

A second audit, on 2026-12-08, is in `docs/IMPLEMENTATION_STATUS.md`; the
names below were checked for existence then and are listed in
`docs/integrations/README.md`.

Only RegKG has been read. The owner's account lists other repositories whose
names suggest a role here (for example Autonomous-Cyber-Defense,
Disease-Intelligence-Graph, MarketAnalytics360, Network-Science-Discovery-Engine,
Graph-Intelligence-Hub, agent-control-plane, and several science knowledge
graphs). **None has been opened**, so nothing is claimed about what they
contain or whether they are fit to integrate. Each needs the same audit RegKG
got (REGKG_BASELINE.md) before an integration is designed; see BACKLOG.

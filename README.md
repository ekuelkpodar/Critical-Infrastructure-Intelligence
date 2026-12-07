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
| 16 sector profiles, 57 sources, 70 targets | written, **all unreviewed candidates** |
| Catalog validation | done |
| Deterministic offline planner (`sector-plan --dry-run`) | done |
| Coverage report with explicit denominators | done |
| Append-only evidence store with three-actor review | done, not yet populated |
| Three-valued assessment engine | done, ships with no real rules |
| RegKG bridge: shared IDs, read-only corpus and store reader, 50-industry map | done |
| Dataset collector: allowlist, caps, hashed raw store, manifest, resume, refresh | done; adapters for CISA KEV and openFDA enforcement (both run live) and EIA (waiting for a key); three sources approved by the owner, the rest blocked |
| Source review packets with quoted terms | written for 6 sources; 3 unreadable; [docs/source-review](docs/source-review/README.md) |
| Graph vocabulary, entity registry, bounded neighbourhood query | done |
| Chemical prototype loader (facility, process, chemical, permit, enforcement, release, supplier) | done on synthetic records only |
| Changes report: observed CFR changes, candidate documents, sectors to look, evidence packet | done; runs on RegKG's committed records, and with `--raw` on fetched datasets (KEV entries and openFDA recall reports dated in the window) |
| Dataset loader: fetched records become entities and candidate assertions citing the raw artifact | done for CISA KEV and openFDA; nothing loaded is reviewed |
| Review queue and decision commands | done |
| Local read-only `/v2` API (loopback, no auth) and offline coverage page | done |
| Real dataset adapters, search, product API with auth, analyst UI | **not started** |

Legal text lives in [RegKG](https://github.com/ekuelkpodar/Regulatory-Intelligence-Knowledge-Graph),
which this platform reads and never writes (ADR 0002). RegKG holds 23 of the
45 CFR targets selected here; none is reviewed. This repository has fetched
nothing itself, and no source's terms have been confirmed by a person, so
every planned job reports `needs_source_review`.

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

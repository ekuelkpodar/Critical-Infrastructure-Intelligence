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
| Collection adapters, ingestion, search, API, UI | **not started** |

Nothing has been fetched from any source. No source's terms, endpoint or
coverage has been confirmed by a person, so every planned job reports
`needs_source_review`. See [docs/PLAN.md](docs/PLAN.md) for the roadmap.

## Use

```
pip install -e ".[dev]"
cii validate
cii list-sectors
cii sources
cii sector-plan --dry-run --pilot        # the six rank-1 sectors
cii sector-plan --dry-run --all --json
cii sector-coverage --all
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
```

## Ground rules

- A sector profile is a discovery scope. Sector membership, a NAICS code or a
  target link never establishes that a rule applies to anyone.
- One canonical record per legal instrument or dataset, shared across sectors.
- Every assertion carries its source, artifact, evidence and dates. The
  proposer, reviewer and approver must be three different actors; nothing is
  approved automatically.
- Missing or conflicting facts produce `unknown`, never a guess.
- Coverage is complete selected targets over selected targets. Counting
  profiles or planned jobs is not coverage.
- Public, permitted sources only. No PCII, CUI, classified or sensitive
  facility data.

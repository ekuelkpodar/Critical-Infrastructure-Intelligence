# Critical Infrastructure Intelligence

An evidence-first intelligence layer across the 16 U.S. critical infrastructure
sectors: versioned law, public data sources, facilities, dependencies and
events, connected with provenance and human review.

It helps analysts answer: what changed, what might be affected, what evidence
supports the link, what is still unknown, and what to review next.

**This is research and decision support. It is not legal advice or a
compliance determination.**

![The evidence console: sixteen sectors, their targets, datasets and review counts](docs/images/console.png)

*The evidence console (`cii dashboard`), built on 2026-12-09 from the build
machine's local data. Every figure is a count; nothing shown has been
reviewed by a person. The law counts come from an unmerged RegKG branch.*

## Status

Early prototype, built by one person with an AI assistant. **Nothing in it
has been reviewed**, so by default the API and the analytics answer
nothing; loaded evidence appears only when candidates are asked for, and
is labelled.

| | |
| --- | --- |
| Sectors with a module | 16 of 16, each at M3 from the code alone ([docs/SECTOR_MATRIX.md](docs/SECTOR_MATRIX.md)) |
| Engines | cyber and economic, 2 of the 5 planned, and a recall engine shared by Healthcare and Food and Agriculture ([docs/ENGINE_MATRIX.md](docs/ENGINE_MATRIX.md)) |
| Sources | 59 listed; 17 verified and approved by the owner, each with an adapter; 16 fetched (EIA waits for a key) |
| Evidence held locally | 143,615 candidate assertions, each re-checked against the bytes it was read from; none reviewed; none committed |
| Tests | 359 pass; 154 gold questions on a synthetic corpus, run in CI |
| Not started | authentication, tenant isolation, search, an analyst application, a reviewed benchmark over real data |

A registered module is not a finished product. M6 needs review by a
person other than the proposer, and M7 needs security work that does not
exist. The honest state of each piece is in
[docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md).

### Sectors

Most sectors hold a **pilot sample of one state (Delaware)** or totals and
counts only. Each sector page says what is read, what is deliberately not
read, and what is not built.

| Sector | What it holds | Source |
| --- | --- | --- |
| Chemical | 196 facilities with industry codes; EPA inspection and enforcement summaries for 52; 722 federal cases | EPA FRS, EPA ECHO |
| [Healthcare](docs/sectors/health.md) | 13 hospitals; counts over the 1,113 drug and device recall reports FDA dated September to November 2026, through the recall engine | CMS, openFDA |
| Energy | module and adapter only; never fetched | EIA (needs a key) |
| [Information Technology](docs/sectors/it.md) | 1,853 exploited vulnerabilities and what NVD publishes for 1,851 of them, including 23,458 product identifiers, through the cyber engine | CISA KEV, NVD |
| [Water and Wastewater](docs/sectors/water.md) | 1,362 drinking-water systems; no contacts or violations | EPA SDWIS |
| [Financial Services](docs/sectors/fin.md) | 99 insured institutions; reported figures only | FDIC BankFind |
| [Transportation](docs/sectors/trans.md) | 11 public-use aviation facilities; no positions | BTS |
| [Critical Manufacturing](docs/sectors/crit-mfg.md) | industry statistics for four industries, through the economic engine | Census County Business Patterns |
| [Commercial Facilities](docs/sectors/comm-fac.md) | industry statistics for six groups, each broader than the sector | Census County Business Patterns |
| [Food and Agriculture](docs/sectors/food-ag.md) | industry statistics for eight groups, with no farm figures because the source has none; counts over the 289 FDA food recall reports dated September to November 2026 | Census County Business Patterns, openFDA |
| [Communications](docs/sectors/comms.md) | industry statistics for three groups; 2,478 national and state coverage rows from June 2021 | Census County Business Patterns, FCC open data |
| [Emergency Services](docs/sectors/emerg.md) | 26 federal disaster declarations | OpenFEMA |
| [Nuclear](docs/sectors/nuclear.md) | the list of 95 licensed power reactor units; no findings or security detail | NRC |
| [Defense Industrial Base](docs/sectors/dib.md) | national obligation totals for one agency and year; no award or contractor | USAspending |
| [Government Facilities](docs/sectors/gov-fac.md) | 109 counts of assets by state; no building or address | GSA |
| [Dams](docs/sectors/dams.md) | 94 summary counts; no single dam, hazard class or condition | National Inventory of Dams |

### What the software does

- **Catalog and planning.** A 16-sector taxonomy with permanent ids, one
  profile per sector, a source and rights registry, and a deterministic
  offline plan (`cii validate`, `cii sector-plan --dry-run`,
  `cii sector-coverage`).
- **Gated collection.** A dataset is fetched only if its source is
  verified, its rights are approved by the owner, an adapter exists and
  `--live` is given. Responses are size-capped, hashed and kept unchanged
  in a local raw store (`cii collect`).
- **Evidence store.** Fetched records become entities and candidate
  assertions that cite the raw artifact (`cii load`). The store is
  append-only. Proposer, reviewer and approver must be three different
  people, so with one person nothing is approved.
- **Modules.** Each sector and engine is one module with its own
  vocabulary, bindings and stored questions. A sector reads an engine's
  data by declaring it; it never imports another sector
  ([docs/architecture](docs/architecture/README.md)).
- **Questions.** Query by recorded facts across sources with citations
  (`cii find`), and each module's stored questions (`cii analytics`). They
  list or count; they compute no scores, estimates or rankings.
- **Law.** Reads [RegKG](https://github.com/ekuelkpodar/Regulatory-Intelligence-Knowledge-Graph)
  for versioned legal text, read-only, and reports observed changes with a
  hash-stamped evidence packet (`cii changes`).
- **Checks.** Product maturity worked out from code and data, never
  declared (`cii status`); gold questions and a citation audit
  (`cii evaluate`).
- **Serving.** A read-only `/v2` API on loopback with no authentication
  ([docs/API.md](docs/API.md)), and the offline console page above, for
  all sectors or one (`cii serve`, `cii dashboard`).

### Sources

The owner has approved 17 sources: CISA KEV, NVD, openFDA and EIA without
a use limit, and 13 for non-commercial research only (EPA FRS, ECHO and
SDWIS, FDIC BankFind, CMS provider data, BTS, Census County Business
Patterns, OpenFEMA, NRC, USAspending, GSA, the National Inventory of Dams
and the FCC open data portal). Several are narrowed further, to totals,
counts or national and state rows. Two more EPA sources (TRI, RMP) have
rights approved but no confirmed endpoint. The other 40 are unapproved and
their jobs report `needs_source_review`. What was read about each source,
with its terms quoted, is in
[docs/source-review](docs/source-review/README.md).

Legal text lives in RegKG, which this platform never writes (ADR 0002).
RegKG's default branch holds 23 of the 45 CFR targets selected here, and
44 once its pull request 9 is merged; none is reviewed.

See [docs/PLAN.md](docs/PLAN.md) for the roadmap and
[docs/architecture/BACKLOG.md](docs/architecture/BACKLOG.md) for the order
of work.

## Use

```
pip install -e ".[dev]"
cii validate
cii list-sectors
cii sources
cii sector-plan --dry-run --pilot        # the rank-1 sectors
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

All commands are offline except `cii collect --live`. Add `--json` for machine-readable output.

## Layout

```
src/cii/data/taxonomy.yaml     16 sectors (permanent sector_id values)
src/cii/data/sources.yaml      source and rights registry (the fetch allowlist)
src/cii/data/targets.yaml      canonical instruments and datasets, shared across sectors
src/cii/data/profiles/*.yaml   one discovery-scope profile per sector
src/cii/data/industry_map.yaml RegKG's 50 industries mapped to sectors
src/cii/catalog.py             loading and cross-file validation
src/cii/planner.py             deduplicated dry-run plan with a reproducible hash
src/cii/coverage.py            coverage records
src/cii/raw.py                 immutable content-addressed raw store and manifest
src/cii/collect.py             gated, bounded dataset collection
src/cii/store.py               append-only assertions, review events, target states
src/cii/graph.py               edge vocabulary, entities, neighbourhood, facts
src/cii/ontology.py            universal vocabulary and module-owned extensions
src/cii/modules.py             the sector/engine module interface and registry
src/cii/datasets.py            held dataset copies -> candidate assertions
src/cii/query.py               questions over recorded facts, with citations
src/cii/status.py              product maturity and capability flags, worked out
src/cii/evaluate.py            gold questions and the citation audit
src/cii/changes.py             observed changes, candidate documents and evidence packets
src/cii/assess.py              applicable / not_applicable / unknown with a trace (no real rules)
src/cii/regkg.py               read-only bridge to RegKG
src/cii/sectors/               16 sector modules, one file each
src/cii/engines/               engine modules: cyber, economic, recalls
src/cii/adapters/              17 dataset adapters, one per approved source
src/cii/api.py                 local read-only /v2 API
src/cii/dashboard.py           the offline evidence console
docs/sectors/                  what each sector module reads and does not
docs/source-review/            what was read about each source, and the owner's decisions
docs/architecture/, docs/adr/  structure, dependency rules, backlog and decisions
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

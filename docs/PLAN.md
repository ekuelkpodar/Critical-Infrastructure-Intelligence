# Development plan

Derived from *Critical Infrastructure Intelligence Platform Roadmap* (5 Dec 2026).
The roadmap's phases and exit gates are kept; this file tracks where the
repository stands against them.

## Relationship to RegKG

RegKG is the canonical legal store and this platform reads it (ADR 0002).
The audit of RegKG at a pinned commit is in [REGKG_BASELINE.md](REGKG_BASELINE.md).
Its main finding: the roadmap says 14 CFR parts are held, but RegKG now holds
all 168 parts its catalog names, with 69,667 unreviewed candidates.

## Architecture

The platform is a modular monorepo: a shared core with sector and engine
modules ([ADR 0003](adr/0003-modular-monorepo.md), [docs/architecture](architecture/README.md)).
The backlog and acceptance criteria there take over from the step list below
for anything architectural.

## Phase status

| Phase | Roadmap exit gate | Status |
| --- | --- | --- |
| 0 Audit and pin | Reproducible baseline, limitations, source-rights inventory | Done: commit pinned, tests run, counts reconciled. No source's rights are confirmed in either repository |
| 1 Sector model | Exactly 16 stable IDs, no alias collisions, deterministic validation, legacy taxonomy compatible | Done. 50 RegKG industries mapped to sectors, unreviewed |
| 2 Planner and coverage | Shared targets become one job; dry run has no network or writes; explicit denominators | Done. Coverage reads RegKG's committed records |
| 3 Bounded pilot | Fixtures, hashes, reproducible manifests for six sectors | Partly. Legal half: RegKG's default branch holds 23 of 45 CFR targets (44 on its pull request 9). Datasets: 3 of 25 targets have an adapter (KEV and openFDA fetched live, EIA waiting for a key); 3 of 57 sources approved |
| 4 Review and usability | Reviewer gate, citation accuracy, benchmark | Review rules exist in both stores; nothing reviewed; `cii evaluate` runs a synthetic gold set and a citation audit, no reviewed benchmark |
| 5-8 | Expansion, entities, analytics, production | Not started |

## What was built first, and why

The roadmap's next action 3 is "profiles + source/rights registry +
deterministic offline planner + coverage dashboard before adding ingestion
breadth". That needs no network and no RegKG, so it came first:

1. Typed catalog: taxonomy, source registry, canonical targets, 16 profiles.
2. Cross-file validation enforcing the Phase 1 gate.
3. Offline planner with deduplication, reverse mapping and a plan hash.
4. Coverage records per sector and jurisdiction layer with L0-L7 maturity.
5. Append-only evidence store with separated proposer / reviewer / approver.
6. Three-valued assessment engine with a full trace.

## Next steps, in order

1. **Owner: merge RegKG pull requests 8 and 9** (README corrections, then
   the 21 added parts). Until 9 is merged, `cii regkg-status` against
   RegKG's default branch still shows 22 targets not held.
2. **Owner: run `add-part` in the main RegKG store** for the 21 added parts,
   so their text is held there, and decide whether RegKG should accept
   hyphenated part numbers (41 CFR 102-74 is the one target left out).
3. ~~Make the planner RegKG-aware~~ Done: law jobs are `held`, `regkg_resume`
   or `regkg_ingest`; only dataset jobs count as fetches here.
4. **Owner: decide on the remaining source review packets** in
   [source-review/](source-review/README.md). CISA KEV, openFDA and EIA were
   approved by the owner on 2026-12-07. KEV was fetched live once the same
   day (catalog 2026.12.04, 1,814 entries, one request; the raw file is kept
   locally and not committed). openFDA enforcement was fetched live
   once without a key (300 records, a sample). The EIA adapter is written
   and waits for a key. Both fetched datasets load into the evidence store
   as unreviewed candidates (`cii load`), and `cii changes --raw` lists their
   records dated in the window beside the CFR changes. openFDA recall status
   is deliberately not loaded or compared, following the source's caution. The EPA sources have
   no data licence on the pages read, and EPA's general page speaks of
   non-commercial use: settle that before a paid product. NVD, CMS and BTS
   documentation could not be read automatically.
5. ~~Dataset collection framework~~ Done on synthetic fixtures: gates
   (verified source, approved rights, adapter, explicit live flag), https and
   host allowlist on every hop, size and request caps, hashed raw store,
   manifest, resume. The CISA KEV adapter is written from the published schema and
   tested on a synthetic file. **Still needed:** adapters for the other pilot
   datasets. EPA FRS now reads EPA's bulk file and has run live; ECHO needs a confirmed endpoint.
6. ~~Chemical data model~~ Done: `FacilityRecord` is the shape an adapter
   emits; loading creates entities and candidate edges and facts.
   **Still needed:** real records (after step 4), and a person to propose
   which provisions are relevant to which activity.
7. ~~Read API and coverage page~~ Done as a local, loopback-only, GET-only
   API ([API.md](API.md)) and `cii dashboard`. **Still needed:** authentication
   and tenancy before anything is exposed; changes, alerts and write endpoints.
8. **Retrieval benchmark** of 100+ labeled questions before any vector or
   graph retrieval.

## MVP 1 workflow: "what changed and what might need review?"

`cii changes --since DATE` answers the first half from RegKG's committed
change logs and link proposals: per part and eCFR amendment date, the
sections changed, the Federal Register documents that might explain it
(listed, never selected), proposed rules naming the part, and the sectors
whose profile names the part. `--packet` writes it as a hash-stamped JSON
evidence packet.

What it cannot say yet: the legal effective date (nobody has recorded one in
RegKG), which activities or assets are affected (no reviewed relevance links
exist), or anything about the parts RegKG does not hold. Weekly refresh needs
the owner to re-run RegKG's ingestion; nothing here schedules it.

## Review capacity

The project has one person. Independent review needs two beyond the
proposer, so nothing can be `approved` yet; see ADR 0002 for how single-person
review is labelled. 69,667 candidates in RegKG plus everything here is far
more than one reviewer can clear, so review should be scoped to one narrow
slice (for example 40 CFR 68 for the chemical prototype) before anything else
is ingested.

## Open decisions

- A second reviewer, or acceptance that outputs stay "reviewed, not approved".
- Which narrow slice to review first.

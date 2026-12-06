# Development plan

Derived from *Critical Infrastructure Intelligence Platform Roadmap* (5 Dec 2026).
The roadmap's phases and exit gates are kept; this file tracks where the
repository stands against them.

## Starting point

The roadmap assumes the platform extends the RegKG repository (canonical legal
text pipeline, eCFR adapter, 50-industry catalog). This repository started
empty and RegKG was not available to the session that began the work, so:

- This codebase is standalone and does not copy or depend on RegKG code.
- Phase 0 (audit and pin RegKG) is **not done**.
- The mapping from the 50 legacy industry profiles to the 16 sectors is **not
  done**; see ADR 0001 for how it will attach.
- Whether this becomes a layer inside RegKG or a separate package that reads
  RegKG's store is an open decision.

## Phase status

| Phase | Roadmap exit gate | Status |
| --- | --- | --- |
| 0 Audit and pin | Reproducible RegKG baseline, source-rights inventory | Not started (needs RegKG access) |
| 1 Sector model | Exactly 16 stable IDs, no alias collisions, deterministic validation, legacy taxonomy compatible | Done except legacy compatibility |
| 2 Planner and coverage | Shared targets become one job; dry run has no network or writes; explicit denominators | Done |
| 3 Bounded pilot | Fixtures, hashes, reproducible manifests for six sectors | Next |
| 4 Review and usability | Reviewer gate, citation accuracy, benchmark | Store and review rules exist; no UI, no benchmark |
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

1. **Human review of the source registry.** Every source is `candidate`. For
   the pilot sources (eCFR, Federal Register, EPA ECHO/SDWIS, EIA, CMS,
   openFDA, CISA KEV, NVD, BTS) confirm endpoint, terms, rate limits and
   redistribution rights, then promote them. The planner will not mark a job
   `ready` until this happens.
2. **Review the target lists.** Labels and part selections in `targets.yaml`
   are leads written from general knowledge, not checked against the eCFR.
3. **Collection layer (Phase 3).** One typed adapter interface: allowlisted
   hosts from the registry, bounded fetch, size caps, redirect limits,
   immutable raw artifact with a manifest (URL, timestamp, hash, parser
   version, terms), checkpoint and resume. Start with eCFR, reusing RegKG's
   adapter if the repositories are joined.
4. **Pilot fixtures.** One or two legal targets and one public dataset sample
   for each of the six rank-1 sectors, recorded through `record_target`.
5. **Chemical prototype.** Facility, chemical, process, permit/rule,
   release/inspection and supplier records from public data, as candidate
   assertions in the evidence store.
6. **Read API (`/v2`)** over catalog, coverage and changes once request and
   response contracts and authentication are designed.
7. **Retrieval benchmark** of 100+ labeled questions before any vector or
   graph retrieval is added.

## Decisions needed from the project owner

- Join with RegKG (monorepo, dependency, or shared store)?
- Named owners for the 16 profiles (currently a role placeholder).
- Who the independent reviewers and approvers are.

# Migration plan

Rule for every step: the full test suite passes before and after, stable
identifiers do not change, and nothing already stored is rewritten. A step
that cannot meet that is split until it can.

| Step | Change | Must stay working | State |
| --- | --- | --- | --- |
| 0 | Audit; correct documents that disagree with the code | everything | done |
| 1 | Vocabulary becomes `cii.ontology` with owned extensions; `graph.ENTITY_KINDS` / `PREDICATES` stay as live views | every graph test; stored assertions unchanged | done |
| 2 | Module interface and registry (`cii.modules`); chemical loader becomes `sectors/chem`, old import path kept | chemical tests through the old path | done |
| 3 | Dataset bindings move from a table in `datasets` to their owning modules (health, energy, cyber) | reloading real KEV and openFDA data proposes nothing new (checked: 1,814 and 300 records skipped) | done |
| 4 | Sector-scoped API and coverage page; `/v2/modules`, `/v2/ontology` | unscoped API answers exactly as before | done |
| 5 | Layering enforced by test | n/a | done |
| 6 | **Owner decisions** before real data in chem and energy: EPA sources (approved 2026-12-07, research use only); an EIA key | n/a | EPA done; EIA key waiting |
| 7 | Chemical reference module on real data: one approved EPA source, adapter, binding, loaded facilities, changes | synthetic chemical tests | adapter and binding done on synthetic records; no live run has succeeded |
| 8 | Energy: first live EIA run; confirm or correct field names | synthetic energy tests | blocked on 6 |
| 9 | Authentication and authorization on the API; then non-loopback binding becomes possible | read-only loopback mode | not started |
| 10 | Tenant isolation: one store and raw directory per tenant, resolved from the authenticated principal, never from a request parameter | single-tenant mode | not started |
| 11 | Evaluation: a reviewed gold set and a benchmark run in CI | n/a | harness and a synthetic gold set run in CI (`cii evaluate`); a reviewed gold set over real data is not started and needs a reviewer |
| 12 | Audit each external repository, then integrate through a pinned reader or client (one at a time) | n/a | not started |
| 13 | Engines beyond cyber (supply chain, economics, scientific, systemic risk), each as an engine module with its own source approvals | all modules | not started |
| 14 | Agentic assistance, only after 9 to 11: retrieval that cites or abstains, proposals that enter the review queue as candidates, no write access to decisions | review rules | not started |
| 15 | Remaining 13 sectors, in `mvp_rank` order (IT, water, transportation first) | all modules | IT done on the cyber engine's data (ADR 0004). Water and transportation wait on source decisions; the other ten have no reviewed source |
| 16 | Module contract gains `consumes` and `analytics`, both optional; interface stays version 1 | every module written before them | done |
| 17 | Isolation test becomes recursive, before any module becomes a package | n/a | done |
| 18 | Product maturity computed by `cii status`; the sector matrix generated | n/a | done |
| 19 | Decide who owns EPA FRS and ECHO once Water needs them (BACKLOG A1). Moving a binding changes no stored assertion: evidence names the source, not the module | Chemical analytics and reload idempotence | needs an ADR |

## What is deliberately not being done

- Renaming working files into new packages for tidiness.
- A message bus. There is one process and one writer; events are the
  append-only tables (`review_event`, `target_event`, the raw manifest).
  A queue is justified when a second consumer exists.
- A service per sector.
- Entry-point plugin loading, until a module lives outside this repository.

## Rebuilding a store after an adapter or engine version changes

The assertion table is append-only, and a record already loaded with the
same content is skipped. So when an adapter starts reading more from the
same bytes (NVD adapter 2, 2026-12-17: one entry per product identifier),
an existing store does not gain the new facts by reloading.

1. Keep the old store file; nothing in it is altered.
2. A held copy belongs to one adapter version. If the bytes were fetched
   longer ago than the source's refresh wait, collect the target again
   (`cii collect <target> --live`); within the wait, the collector reuses
   the bytes already held.
3. Load every held dataset into a new store file (`cii load <target>
   --raw <raw> --db <new>`), then run `cii evaluate --audit` on it.
4. Reviews are not carried across. No store has a review today; once one
   does, this procedure needs a way to carry them, and that is not built.

## Rollback

Steps 1 to 5 are additive. Reverting the commit restores the previous
layout; no stored data was migrated, so there is nothing to undo in a store.

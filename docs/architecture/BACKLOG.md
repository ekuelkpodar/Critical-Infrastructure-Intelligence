# Implementation backlog

In priority order. "Accept when" is the test that closes the item.
**Owner** means it needs a decision or credential only the owner can give.

## Now (reference sectors)

| # | Item | Accept when | Blocked by |
| --- | --- | --- | --- |
| B1 | ~~Approve or decline EPA sources~~ Done 2026-12-07: all four approved for research use only. Open: confirm endpoints for TRI, ECHO and RMP from EPA's documentation; confirm commercial use before any paid product | endpoints recorded with their source page | reading EPA documentation |
| B2 | ~~Chemical: first successful live FRS run~~ Done 2026-12-07 from EPA's bulk file: 196 pilot facilities loaded as candidates; reload proposes nothing. Next for chemical: a second EPA source (TRI, ECHO or RMP) so facilities carry more than identity | an endpoint confirmed from EPA's documentation; adapter and binding; candidates only | the owner confirming the endpoint |
| B2a | ~~Chemical: a second EPA source~~ Done 2026-12-08: EPA ECHO's exporter file is fetched; EPA's summary figures for 52 pilot facilities load as "as reported" facts on the FRS entities. ~~Next: ECHO's case file~~ Done 2026-12-08: 722 federal cases naming Delaware facilities, each an enforcement action with milestones, law sections cited, conclusions and EPA's outcome. Not done: which violation was alleged against which facility (the file's violation table is per case, not per facility), and state-led cases | adapter and binding; stages kept distinct; candidates only | none |
| B2c | ~~Cross-source query~~ Done 2026-12-08: `cii find` and `/v2/find` | n/a | none |
| B2b | ~~Cyber: severity for KEV-listed vulnerabilities~~ Done 2026-12-08: NVD records for the 1,815 CVEs NVD marks as in KEV | n/a | none |
| B3 | ~~Chemical: changes report lists new or changed facility records~~ Done on synthetic records: two fetches are compared (added, no longer listed, changed, with the fields that changed). Not yet seen on real data: only one real FRS copy is held, and the next fetch is at least six days after the first | test on synthetic records and one live run | B2 |
| B4 | Energy: first live EIA run | field names confirmed or corrected; module tests updated to real shape | **Owner** (EIA key) |
| B5 | ~~Healthcare: page beyond the 300-record sample, within caps~~ Done 2026-12-17: one fixed window of report dates (September to November 2026), every report in it, 1,402 held and equal to FDA's count; a partial window is refused. A longer window needs paging, which is not built | `records_held` equals the source total for a chosen window, or the gap is reported | none |
| B6 | Merge RegKG pull requests 8 and 9; load the 21 parts in the main RegKG store | `cii regkg-status` on RegKG's default branch shows 44 of 45 | **Owner** |

## Platform (before any deployment beyond one machine)

| # | Item | Accept when |
| --- | --- | --- |
| P1 | API authentication (signed tokens verified server-side; no secrets in the repository) | unauthenticated request gets 401; tests cover expiry, wrong audience, tampering |
| P2 | Authorization by role and sector scope | a token scoped to `chem` gets 404 on other sectors; scope comes from the token, not the query |
| P3 | Tenant isolation: store and raw directory per tenant | a test with two tenants shows neither can read, list or infer the other's entities, by id or by search |
| P4 | Review in the product: queue, evidence view, decision with reason | a decision made through the API is recorded with actor and is subject to the three-actor rule |
| P5 | Audit log of reads of private data | every private read has an append-only record |
| P6 | Evaluation harness. **Partly done:** `cii evaluate` scores 28 gold questions on the synthetic corpus in CI (accuracy, abstention, citation checks) and `--audit` re-checks any store's citations. **Still needed:** a gold set over real data, which needs a reviewer | citation accuracy and abstention rate reported in CI against a reviewed gold set |
| P7 | Search across held evidence, with citations | a query returns sourced passages or abstains; never generated text without a citation |

## Engines

| # | Item | Accept when |
| --- | --- | --- |
| E1 | Cyber: match KEV products to technologies a tenant declares | matches are candidates with the matching rule recorded; no match is ever presented as "affected" without review |
| E2 | Supply chain: SUPPLIES / DEPENDS_ON from approved public sources; bounded upstream and downstream queries | traversal returns cited edges only; depth and size capped |
| E3 | Systemic risk: cross-sector dependency views built only from reviewed edges | a report lists which sectors share a dependency, with every edge cited; unreviewed edges excluded and counted |
| E4 | Economics: public statistical series as dated facts. Started 2026-12-09: the `economic` engine holds Census County Business Patterns cells. Next: BLS and BEA, each after its own source review | each series has an approved source, an adapter and a loader test |
| E5 | Scientific intelligence: integrate an existing knowledge-graph repository after audit | the repository is pinned and read through one reader module; nothing is copied in |
| E6 | Temporal analytics: as-of queries over facts (`valid_from`, `valid_to`, `observed_at`) | a query for a past date returns what was known then, and says when it was observed |
| E7 | Agent assistance | every agent output is either a cited retrieval or a candidate in the review queue; an agent cannot decide, approve or fetch from an unapproved source; evaluated by P6 |

## Architecture

| # | Item | Accept when |
| --- | --- | --- |
| A1 | Who owns EPA FRS and ECHO. They describe facilities of every kind; Chemical binds them; Water's profile lists them. Options: a shared environmental engine that both consume, or Water gets its own sources only | an ADR; if moved, reloading real data proposes nothing new and Chemical's analytics answer as before |
| A2 | Proposing `SAME_AS` between namespaces (FDA firm, CISA vendor, EPA name) | a person can list likely pairs with the evidence for each and propose one at a time; software proposes none |
| A3 | ~~NVD product identifiers as one fact each~~ Done 2026-12-17 (cyber engine 3, NVD adapter 2, IT module 2; an existing store is rebuilt by loading each held dataset into a new one, see MIGRATION). Was: NVD product identifiers as one fact each, so they can be counted by vendor, product and part with the IT module's CPE schema | a cyber engine version bump with a rebuild plan for existing stores |
| A4 | A fetch record says how it was made (live or fixture) | `cii status` reports M4 only for live fetches |

## External repositories

| # | Item | Accept when |
| --- | --- | --- |
| X1 | Audit each candidate repository as RegKG was audited | a baseline document per repository: pinned commit, tests run, what it owns, licence and data rights |
| X2 | Integrate one at a time through a pinned reader or client | the integration has contract tests against a recorded version; this repository holds none of its code |

## Sectors

| # | Item | Accept when |
| --- | --- | --- |
| S1 | Modules for every sector: done. Built: IT, Water, Financial Services, Transportation, Critical Manufacturing, Commercial Facilities, Emergency Services, Nuclear, Defense Industrial Base (totals only, including contracts by industry code), Government Facilities (GSA counts only), Dams (summary counts only), Food and Agriculture and Communications (both on the economic engine's Census cells; no farm figures, no split by kind of network). Communications also binds the FCC's June 2021 area table (national and state rows). Food and Agriculture also counts FDA food recall reports through the recall engine. **Blocked on the owner:** a NASS key for farm figures (`docs/source-review`, sixth round) | each passes the module contract tests, reaches M3 from the code alone, and adds no core change specific to it |
| S3 | IT beyond vulnerabilities. FedRAMP and SEC EDGAR reviewed 2026-12-08: FedRAMP publishes no data file or API that was found; SEC refuses automated reading. NIST still to review | a source with a documented data file; the owner decides |
| S4 | ~~Water module on EPA SDWIS~~ Done 2026-12-08: approved, fetched, 1,362 pilot systems loaded as candidates, five analytics. Next for Water: violations with stages kept distinct; wastewater (NPDES) | a design note for violations that keeps reported, corrected and resolved apart; a source review for the NPDES files |
| S5 | ~~Financial Services on FDIC BankFind~~ Done 2026-12-08: approved for research use, fetched, 99 pilot institutions loaded as candidates, five analytics | n/a |
| S6 | ~~Healthcare: CMS Hospital General Information~~ Done 2026-12-08: adapter, four analytics, 13 pilot hospitals loaded as candidates. Requests to CMS name the library and the collector, by the owner's decision | n/a |
| S7 | ~~Transportation on BTS NTAD~~ Done 2026-12-08: approved for research use, Aviation Facilities fetched, 11 pilot facilities loaded as candidates, five analytics. Next for Transportation: another NTAD layer (ports or rail), each needing its own field review | n/a |
| S2 | Per-sector analyst pages beyond coverage | each page shows only cited, status-labelled items |

## Review capacity

About 73,000 legal candidates in RegKG and about 16,000 dataset candidates
here are unreviewed, and there is one person. No backlog item changes that.
The honest path is a narrow slice reviewed well; choosing it is the owner's.

# Implementation status (2026-12-08)

Baseline for this pass: commit `30d6f4d` on `claude/charming-keller-7jqhry`,
which is still the repository's default branch (pull request 1 into `main`
is open). 197 tests passed and 1 was skipped before any change; 210 pass
and 1 is skipped after. The skipped test needs a RegKG checkout.

Sector levels: [SECTOR_MATRIX](SECTOR_MATRIX.md). Engines:
[ENGINE_MATRIX](ENGINE_MATRIX.md). Order of work:
[BACKLOG](architecture/BACKLOG.md).

## The ten audit questions

| # | Question | Answer |
|---|---|---|
| 1 | Fully implemented | catalog, planner, coverage; append-only evidence store with the three-actor review rule; ontology with owned extensions; module registry; gated collector with raw store; dataset loading and change reports; graph traversal; `find` query; sector analytics; maturity registry; RegKG reader; read-only `/v2` API; offline console page; evaluation harness and citation audit; CI |
| 2 | Partly implemented | 16 of 16 sector modules (Water, Financial Services, Transportation, Critical Manufacturing, Commercial Facilities, Emergency Services, Nuclear, Defense Industrial Base, Government Facilities, Dams, Food and Agriculture and Communications added after this audit; four of them bind no source and read one state's Census cells); 2 of 5 planned engine modules (cyber, economic), plus a recall engine that holds openFDA for Healthcare and Food and Agriculture; review (commands exist, nothing has been reviewed); regulatory intelligence (changes and candidate relevance only); the console (a generated static page, not an application) |
| 3 | Synthetic data only | Energy (EIA adapter and module, never run live); the gold set (161 questions on hand-written fixtures); the fetch-to-fetch comparison in the changes report |
| 4 | Validated against real data | CISA KEV (1,853), NVD (1,851 CVEs with 23,458 product identifiers), openFDA (1,402 reports: every one FDA dated September to November 2026), EPA FRS (196 pilot facilities), EPA ECHO summaries (52) and federal cases (722), EPA SDWIS (1,362 Delaware water systems), FDIC BankFind (99 Delaware institutions), CMS hospital list (13 Delaware hospitals), BTS aviation facilities (11 Delaware public-use facilities), Census County Business Patterns (103 Delaware industry cells), OpenFEMA (26 Delaware disaster declarations), NRC list of power reactor units (95 units, the whole list), USAspending totals for the Department of Defense, fiscal year 2025 (33 agency totals and 927 national contract totals by industry code), GSA inventory counts (109 groups by state, indicator and asset type), National Inventory of Dams summary counts (94, for the nation and Delaware), FCC fixed broadband area table for June 2021 (2,478 national and state rows). 143,615 assertions re-checked against their artifacts with no mismatch. All of it is unreviewed |
| 5 | Blocked by credentials | Energy: an EIA key |
| 6 | Blocked by source rights or review | TRI (endpoint to confirm), RMP, and every source of Food and Agriculture's own (it runs on the economic engine's Census cells only); for Communications, FCC licences and the newer broadband map refuse automated reading. 17 of 59 sources are verified and each has an adapter |
| 7 | Missing | 6 sector modules; supply chain, scientific, systemic risk and agentic engines; authentication, authorization, tenant isolation, audit log; a web application; entity resolution; as-of queries; any integration other than RegKG; a reviewed gold set |
| 8 | Architectural defects | see below |
| 9 | Security incomplete | everything beyond "loopback only, read only, no secrets in the repository": see below |
| 10 | Documents that disagreed with the code | corrected in this pass: command count; module count; the layering table; the audit's claim that no repository names had been checked; BACKLOG items S1 and P6 |

## Architectural defects found in this pass

| # | Defect | State |
|---|---|---|
| D1 | The isolation test read only flat files and `from` imports. A module that became a package, used `import cii.x`, or handed a name to `importlib` would have escaped it | fixed: the check is recursive, resolves relative and absolute imports, reads string literals, and is itself tested against 13 ways of cheating |
| D2 | A server scoped to one sector still answered `/v2/find` from every source in the store | fixed: scoped to the sources the sector's profiles list. Still a filter, not a security boundary |
| D3 | A sector could not rely on an engine's data without binding it again or importing the engine | fixed: `consumes` (ADR 0004) |
| D4 | EPA FRS and ECHO describe facilities of every kind and the Water profile lists both, but the Chemical module binds them. Water cannot use them without a decision | open: BACKLOG A1 |
| D5 | Two namespaces for one real organization (`openfda-firm`, `cisa-kev-vendor`, and EPA names) are never linked. Only a person may propose `SAME_AS`, and there is no tool for doing so in bulk | open: BACKLOG A2 |
| D6 | NVD's product identifiers were stored as one list per CVE, so nothing could be counted by product or part | closed 2026-12-17: one fact per identifier, with the part, vendor and product it spells out; at most 100 identifiers per CVE are read |
| D7 | `cii status` cannot tell a raw store built from fixtures from one fetched live. It trusts the directory it is given | open: documented; a fetch record should carry how it was made |
| D8 | The API server is single-threaded on one SQLite connection | acceptable for one local user; revisit with authentication |

## Security: what exists and what does not

Exists: no network without `--live` and a verified, rights-approved source;
https only; host allowlist checked on every redirect; byte and request
caps; API keys only from the environment and scrubbed from records; the API
refuses to bind to anything but loopback and refuses every method but GET;
candidates never leave through the API; software cannot propose the two
human-only judgements; the proposer cannot review their own assertion.

Does not exist: authentication; authorization; roles; tenant isolation;
audit log of reads; data classification on records; retention policy;
backup and restore; dependency vulnerability monitoring; any agent, and so
any agent sandbox. Nothing here may be exposed beyond one machine.

## Documents asked for and not written

A document describing something unbuilt would be a claim. These wait for
the thing they describe: `SECURITY_MODEL`, `AGENT_GOVERNANCE`,
`DEPLOYMENT_GUIDE`, `CROSS_SECTOR_INTELLIGENCE`, `MASTER_ARCHITECTURE`
(today: `architecture/README.md` and the ADRs), `DATA_SOURCE_CATALOG`
(today: `cii sources` and `source-review/README.md`), `ONTOLOGY_REFERENCE`
(today: `cii modules` and `/v2/ontology`), `API_REFERENCE` (today:
`API.md`), `DEVELOPMENT_GUIDE` (today: `CLAUDE.md`). Sector documents exist
for sectors with a module beyond the three reference ones: `sectors/it.md`.

## Directories asked for and not created

`apps/`, `packages/`, `deployments/`, `security/`, `workflows/`,
`integrations/` (code), and per-sector packages. Each waits for code that
needs it. Flat modules stay flat until one outgrows a file; the
architecture test already holds for packages when that happens.

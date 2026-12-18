# Engine matrix

The eight shared capabilities, and what exists for each. One more engine,
`recalls`, is shared by two sectors and is not one of the eight; it is
described after the table. "Exists" means code
with tests in this repository; a plan is not listed as a capability.

| # | Capability | Where it lives | What works | Real data | Not built |
|---|---|---|---|---|---|
| 1 | Knowledge graph and ontology | core: `ontology`, `graph`, `query`, `store` | owned ontology extensions; cited edges and facts; bounded traversal; `find` across sources with conditions, follow and counts; sector analytics | 143,615 candidates from sixteen sources on the build machine | entity resolution (a `SAME_AS` claim can only be proposed by a person), semantic search, as-of queries, GraphRAG, RDF/OWL/SHACL export |
| 2 | Regulatory intelligence | core: `regkg`, `changes`, `assess`; law itself in RegKG | read-only reader pinned to a RegKG commit; observed CFR changes per sector; candidate relevance; an assessment engine with no real rule | RegKG holds 23 of 45 CFR targets on its default branch, 44 on its unmerged pull request 9 | proposed-rule tracking, obligation extraction, agency intelligence; nothing in RegKG is reviewed |
| 3 | Defensive cybersecurity | engine module `cyber` | CISA KEV and NVD ingestion; one vulnerability entity across both; severity, weakness and product identifiers as published, one fact per identifier so they can be counted by vendor, product and part | 1,853 KEV entries and 1,851 NVD records with 23,458 product identifiers (fetched 2026-12-17) | STIX/TAXII, asset inventory, control mapping, remediation workflow; no scanning of anything, by design |
| 4 | Supply chain | none | nothing. `SUPPLIES` and `DEPENDS_ON` exist in the core vocabulary and no source feeds them | none | everything |
| 5 | Economic and market | engine module `economic` | Census County Business Patterns: one cell per year, state and industry with establishments, employment and payroll, and the Bureau's noise flag beside each figure; a figure flagged not available is absent, never zero. USAspending obligation totals for one agency and fiscal year, by award category and sub-agency, and contract totals by NAICS industry code; no award or recipient | 103 Delaware cells for 2023; 33 Department of Defense totals and 927 industry totals for fiscal year 2025 | spending totals by place or product code; BLS, BEA and other series; county level; time series; any estimate, index or forecast |
| 6 | Scientific and technology | none | nothing | none | everything |
| 7 | Network science and systemic risk | none | nothing | none | everything |
| 8 | Governed agentic intelligence | none | nothing. The rule an agent would run under exists: software may propose candidates, never decide, and may not propose the two human-only judgements | none | everything |

## The recall engine

`engines/recalls.py` owns `openfda` and the `recall` kind: FDA recall
enforcement reports for drugs, devices and food, and the firm each names.
It was the Healthcare module's source until the owner decided on
2026-12-09 to move it, so that Food and Agriculture could read the food
reports; a sector may consume an engine's source, never another sector's.
Healthcare and Food and Agriculture both consume it: Healthcare counts
the drug and device reports, Food and Agriculture the food ones. The move changed
nothing about the records: the same ids, no recall status, and never an
alert. Since 2026-12-17 it holds every report FDA dated from 1 September
to 30 November 2026 (1,402: 285 drug, 828 device, 289 food), where before
it held the 100 most recent of each kind. An answer that returns fewer
reports than FDA counts for the window is refused whole. It has no capability flag of its own, because
it is not one of the eight capabilities; a sector that consumes it shows
`knowledge_graph` only.

## Which sector uses which

`cii status --verbose` prints this per sector, and `/v2/capabilities` serves
it. A capability is on for a sector only when the sector has something to
use it with:

- **knowledge_graph**: the sector's module binds or consumes a source.
- **regulatory**: the sector's profile lists CFR parts. This is on for all
  16 and means "there is a discovery scope", never "these rules apply".
- **cyber**: the sector's module consumes a source the cyber engine owns.
  Today that is Information Technology only.
- **economic**: the sector's module consumes a source the economic engine
  owns. Today that is Critical Manufacturing, Commercial Facilities,
  Defense Industrial Base, Food and Agriculture and Communications.
- The other four are off everywhere because the engine does not exist.

## Rules every engine follows

An engine owns its sources (one owner per source) and never claims a sector.
A sector that needs an engine's data says so with `consumes`; it does not
bind the source again and does not import the engine. Checked by
`modules.check` and `tests/test_architecture.py`.

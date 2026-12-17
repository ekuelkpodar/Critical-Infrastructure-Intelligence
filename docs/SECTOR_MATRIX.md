# Sector matrix

Two scales, kept apart:

- **Product maturity** (M0 to M7): how far a sector's software has come.
  Worked out by `cii status` from the code and the data held; nobody types
  a level in. A level counts only when every level below it holds.
- **Target coverage**: how much of each sector's legal and dataset scope has
  been collected. See `cii sector-coverage`.

| Level | Meaning | How it is checked |
|---|---|---|
| M0 | Sector taxonomy and profile exist | the catalog loads |
| M1 | Module registered | a module serves the sector |
| M2 | Ontology and record schemas implemented | the module adds vocabulary or a schema, and binds or consumes a source |
| M3 | Dataset adapters validated on fixtures | the gold set's corpus runs the adapter |
| M4 | Approved real data collected and loaded | the raw store has a fetch and the evidence store has its assertions, from a verified, rights-approved source |
| M5 | Evidence-backed queries and analytics | at least one of the module's analytics has evidence to answer from |
| M6 | Reviewed real-data evaluation and usable dashboard | **not reachable today:** needs a reviewed gold set, and review needs a person other than the proposer |
| M7 | Security and operational readiness validated | **not reachable today:** authentication, authorization and tenant isolation are not built |

## From the code alone

This table is what `cii status --all --markdown` prints with no data
directory, which is all a fresh checkout or CI has. A test fails if it
drifts from the code. Levels past M3 need data, so they read "not measured"
here and the sector stays at M3.

| Sector | Rank | Module | Maturity | Binds | Consumes | Analytics | Capabilities on |
|---|---|---|---|---|---|---|---|
| Chemical (`chem`) | 1 | chem | M3 | epa-echo, epa-frs | - | 5 | knowledge_graph, regulatory |
| Commercial Facilities (`comm-fac`) | 2 | comm-fac | M3 | - | census-cbp | 6 | knowledge_graph, regulatory, economic |
| Communications (`comms`) | 2 | comms | M3 | fcc-opendata | census-cbp | 8 | knowledge_graph, regulatory, economic |
| Critical Manufacturing (`crit-mfg`) | 2 | crit-mfg | M3 | - | census-cbp | 5 | knowledge_graph, regulatory, economic |
| Dams (`dams`) | 2 | dams | M3 | usace-nid | - | 5 | knowledge_graph, regulatory |
| Defense Industrial Base (`dib`) | 3 | dib | M3 | - | usaspending | 10 | knowledge_graph, regulatory, economic |
| Emergency Services (`emerg`) | 3 | emerg | M3 | fema | - | 5 | knowledge_graph, regulatory |
| Energy (`energy`) | 1 | energy | M3 | eia | - | 1 | knowledge_graph, regulatory |
| Financial Services (`fin`) | 2 | fin | M3 | fdic-bankfind | - | 5 | knowledge_graph, regulatory |
| Food and Agriculture (`food-ag`) | 2 | food-ag | M3 | - | census-cbp, openfda | 11 | knowledge_graph, regulatory, economic |
| Government Facilities (`gov-fac`) | 3 | gov-fac | M3 | gsa-buildings | - | 4 | knowledge_graph, regulatory |
| Healthcare and Public Health (`health`) | 1 | health | M3 | cms-provider-data | openfda | 7 | knowledge_graph, regulatory |
| Information Technology (`it`) | 1 | it | M3 | - | cisa-kev, nvd | 8 | knowledge_graph, regulatory, cyber |
| Nuclear Reactors, Materials, and Waste (`nuclear`) | 3 | nuclear | M3 | nrc-adams | - | 4 | knowledge_graph, regulatory |
| Transportation Systems (`trans`) | 1 | trans | M3 | bts | - | 5 | knowledge_graph, regulatory |
| Water and Wastewater Systems (`water`) | 1 | water | M3 | epa-sdwis | - | 5 | knowledge_graph, regulatory |
## Measured on the build machine, 2026-12-08

The same command given the local raw store and evidence store
(`--raw var/raw --db var/cii.sqlite`). Those are git-ignored files on one
machine; a new container has neither and would report the table above.

| Sector | Rank | Module | Maturity | Binds | Consumes | Analytics | Capabilities on |
|---|---|---|---|---|---|---|---|
| Chemical (`chem`) | 1 | chem | M5 | epa-echo, epa-frs | - | 5 | knowledge_graph, regulatory |
| Commercial Facilities (`comm-fac`) | 2 | comm-fac | M5 | - | census-cbp | 6 | knowledge_graph, regulatory, economic |
| Communications (`comms`) | 2 | comms | M5 | fcc-opendata | census-cbp | 8 | knowledge_graph, regulatory, economic |
| Critical Manufacturing (`crit-mfg`) | 2 | crit-mfg | M5 | - | census-cbp | 5 | knowledge_graph, regulatory, economic |
| Dams (`dams`) | 2 | dams | M5 | usace-nid | - | 5 | knowledge_graph, regulatory |
| Defense Industrial Base (`dib`) | 3 | dib | M5 | - | usaspending | 10 | knowledge_graph, regulatory, economic |
| Emergency Services (`emerg`) | 3 | emerg | M5 | fema | - | 5 | knowledge_graph, regulatory |
| Energy (`energy`) | 1 | energy | M3 | eia | - | 1 | knowledge_graph, regulatory |
| Financial Services (`fin`) | 2 | fin | M5 | fdic-bankfind | - | 5 | knowledge_graph, regulatory |
| Food and Agriculture (`food-ag`) | 2 | food-ag | M5 | - | census-cbp, openfda | 11 | knowledge_graph, regulatory, economic |
| Government Facilities (`gov-fac`) | 3 | gov-fac | M5 | gsa-buildings | - | 4 | knowledge_graph, regulatory |
| Healthcare and Public Health (`health`) | 1 | health | M5 | cms-provider-data | openfda | 7 | knowledge_graph, regulatory |
| Information Technology (`it`) | 1 | it | M5 | - | cisa-kev, nvd | 8 | knowledge_graph, regulatory, cyber |
| Nuclear Reactors, Materials, and Waste (`nuclear`) | 3 | nuclear | M5 | nrc-adams | - | 4 | knowledge_graph, regulatory |
| Transportation Systems (`trans`) | 1 | trans | M5 | bts | - | 5 | knowledge_graph, regulatory |
| Water and Wastewater Systems (`water`) | 1 | water | M5 | epa-sdwis | - | 5 | knowledge_graph, regulatory |
What the M5 rows rest on: every assertion is an unreviewed candidate, the
Chemical, Water, Financial Services, Transportation, Critical Manufacturing, Commercial Facilities, Food and Agriculture, Communications, Emergency Services and the hospital list are one-state pilot samples, Nuclear is the NRC's whole list of power reactor units (Delaware has none, so a one-state pilot would be empty), Defense Industrial Base is national totals for one agency and one fiscal year, Government Facilities is counts only from one agency's inventory, Dams is summary counts for the nation and one state, Communications also holds the FCC's June 2021 coverage counts for the nation and states (old by the source's own note), Healthcare and Food and Agriculture read one three-month window of FDA
recall reports, and the default API serves none of it until someone reviews it.
Energy stops at M3 because no EIA key has been provided.

## No sector is at M0

Every sector has a module. That is a statement about software, not about
coverage: Food and Agriculture, Critical Manufacturing and Commercial
Facilities bind no source of their own, and with Communications read the economic
engine's Census cells for one state and one year. Food and Agriculture has
no farm figures, because the source has none. Communications cannot tell
wireline, wireless, satellite and cable apart.

Further sources for those two wait for the owner (`docs/source-review`,
sixth round): a USDA NASS key. openFDA was moved to a shared recall
engine, and Food and Agriculture now counts its food recall reports. The FCC portal's 2021 coverage table was approved and is bound by
Communications, national and state rows only.

A module with no data would be a file that makes the matrix look fuller. The
order of work is in `docs/architecture/BACKLOG.md`.

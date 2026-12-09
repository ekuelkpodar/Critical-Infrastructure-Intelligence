# Integrations with other repositories

Only one integration exists: RegKG, read-only, pinned by commit
(`cii/regkg.py`, ADR 0002, `docs/REGKG_BASELINE.md`).

## Candidates named in the platform brief

Checked on 2026-12-08: **only that a repository of that name exists** in the
owner's account, its visibility and its last push. None has been cloned or
read from this project, so nothing is known about its tests, licence, data
rights or maturity, and nothing below should be read as "ready to
integrate". This session's access is limited to this repository and RegKG.

| Brief's name | Repository found | Last push | For which capability | Audited |
|---|---|---|---|---|
| Regulatory-Intelligence-Knowledge-Graph | `Regulatory-Intelligence-Knowledge-Graph` | 2026-12-08 | regulatory (integrated) | yes, see REGKG_BASELINE |
| Autonomous-Cyber-Defense | `Autonomous-Cyber-Defense` | 2026-12-08 | cyber | no |
| MarketAnalytics360 | `MarketAnalytics360` | 2026-12-08 | economic | no |
| Disease Intelligence Graph | `Disease-Intelligence-Graph` | 2026-12-07 | scientific, health | no |
| BiologyWikiKnowledge-graph | `BiologyWikiKnowledge-graph` | 2026-12-06 | scientific | no |
| PhysicsWikiKnowledge-graph | `PhysicsWikiKnowledge-graph` | 2026-12-06 | scientific | no |
| Chemistry knowledge graphs | `chemists-of-wikidata` (the only name that fits; it may not be what was meant) | 2026-12-06 | scientific | no |
| MathKG | `mathkg` | 2026-12-06 | scientific | no |
| AEGIS-T2A | `AEGIS-T2A` | 2026-09-15 | agentic governance | no |
| Critical infrastructure simulation projects | `Critical-Infrastructure`, `Complexity-science-hub`, `Network-Science-Discovery-Engine` (candidates by name) | 2026-06-27, 2026-12-08, 2026-11-28 | systemic risk | no |
| Personal Opportunity Graph | `PersonalOpportunityGraph` | 2026-04-19 | opportunity discovery | no |

Also present and possibly relevant by name: `agent-control-plane`,
`Graph-Intelligence-Hub`, `SystemScienceWikiKnowledge-graph`,
`GovContract360`, `samgovsearch`.

## What an integration must have before any code is written

The same ten points for each, recorded in a baseline document like RegKG's:
repository URL; pinned commit or release; what data it is the canonical
owner of; capabilities; configuration; the API or package contract;
authentication; data licensing; failure handling; integration tests against
a recorded version. This repository holds none of the other's code and
never writes to it.

## Order suggested

1. `Autonomous-Cyber-Defense`, because the cyber engine already exists here
   and the overlap needs settling first (who owns KEV and NVD records).
2. `MarketAnalytics360`, for the first economic series.
3. One science graph, to shape the scientific engine's reader.

Each audit needs the owner to add the repository to a session.

# Commercial Facilities (`comm-fac`)

Module: `cii/sectors/comm_fac.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## What the module is

It binds no source. It reads industry statistics the **economic engine**
holds from Census County Business Patterns, and looks up the industry
group nearest each of CISA's subsectors.

**Every group is broader than the sector.** A figure here is about the
industry group, never about the sector's facilities.

| CISA's term | Industry group read | Why it is broader |
|---|---|---|
| retail | retail trade (NAICS 44-45) | all retail, not shopping centers |
| lodging | accommodation (NAICS 721) | hotels with campgrounds and rooming houses |
| real estate | real estate (NAICS 531) | every kind of property, homes included |
| public assembly, sports leagues, outdoor events | performing arts, spectator sports and related (NAICS 711) | teams, promoters and artists, not venues as such |
| gaming | amusement, gambling and recreation (NAICS 713) | casinos with amusement parks, golf courses and gyms |
| entertainment and media | motion picture and sound recording (NAICS 512) | production and distribution as well as cinemas; no broadcasting |

The matching is this module's reading, for finding statistics. It is not a
classification by CISA or the Census Bureau, and it does not say any
business belongs to the sector or that any rule applies to one.

## Analytics

`cii analytics comm-fac <id> --db <store>` or
`GET /v2/sectors/comm-fac/analytics/<id>`. One per group:
`retail-trade-statistics`, `accommodation-statistics`,
`real-estate-statistics`, `performing-arts-and-spectator-sports-statistics`,
`amusement-gambling-and-recreation-statistics`,
`motion-picture-and-sound-recording-statistics`.

On the build machine's candidates (2026-12-09; Delaware, data year 2023;
every figure below carries the Bureau's low-noise flag):

| Group | Establishments | Mid-March employment | Annual payroll, $1,000 |
|---|---|---|---|
| retail trade | 3,742 | 62,102 | 2,301,980 |
| accommodation | 214 | 4,815 | 154,003 |
| real estate | 1,211 | 5,270 | 340,481 |
| performing arts and spectator sports | 237 | 1,449 | 70,962 |
| amusement, gambling and recreation | 327 | 7,087 | 239,343 |
| motion picture and sound recording | 92 | 722 | 46,810 |

## Read with care

- Counts by industry group in one state for one year. No venue, hotel,
  store or owner is named, and the Bureau's terms forbid using the data to
  identify one.
- Gambling alone is a four-digit industry the pilot does not hold.
- Employment and payroll include noise the Bureau adds on purpose. A figure
  flagged N is absent, never zero.
- Nothing here measures attendance, capacity, crowding or risk.

## Not built

Named venues or owners; four-digit industries; county-level cells; FEMA,
OSHA and SEC data the profile lists (none approved); any time series.

## Acceptance for the next level (M6)

A reviewed gold set over real cells, checked by a person other than the
proposer.

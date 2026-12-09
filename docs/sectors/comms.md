# Communications (`comms`)

Module: `cii/sectors/comms.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## What the module is

It binds no source. It reads industry statistics the **economic engine**
holds from Census County Business Patterns, and looks up the industry
groups nearest the sector's networks.

**The kinds of network are not separated.** CISA describes wireline,
wireless, satellite, cable and broadcast. At the levels held, the first
four are one group. A figure is about the industry group, never about a
network, a carrier or the sector's facilities.

**An establishment is a place of business with paid employees.** An office
or a store counts. A tower, a cable or a station does not.

| CISA's term | Industry group read | Why it is broader |
|---|---|---|
| wireline, wireless, satellite, cable | telecommunications (NAICS 517) | all four kinds of carrier with resellers; they cannot be told apart |
| broadcast | broadcasting, except internet (NAICS 515) | radio and television stations with cable and subscription programming networks |
| communications as a whole | information (NAICS 51) | publishing, software, motion pictures, data processing and libraries as well; most of it is outside the sector |

The matching is this module's reading, for finding statistics. It is not a
classification by CISA, the FCC or the Census Bureau, and it does not say
any business belongs to the sector or that any rule applies to one.

## Analytics

`cii analytics comms <id> --db <store>` or
`GET /v2/sectors/comms/analytics/<id>`. One per group:
`telecommunications-statistics`, `broadcasting-statistics`,
`information-sector-statistics`.

On the build machine's candidates (2026-12-09; Delaware, data year 2023;
every figure below carries the Bureau's low-noise flag):

| Group | Establishments | Mid-March employment | Annual payroll, $1,000 |
|---|---|---|---|
| telecommunications | 258 | 1,950 | 167,807 |
| broadcasting, except internet | 26 | 201 | 15,036 |
| information (whole sector) | 1,070 | 10,680 | 1,346,765 |

## Read with care

- Counts by industry group in one state for one year. No carrier,
  licensee, station or site is named, and the Bureau's terms forbid using
  the data to identify one.
- Wireless and satellite carriers alone are four-digit industries the
  pilot does not hold.
- Employment and payroll include noise the Bureau adds on purpose. A figure
  flagged N is absent, never zero.
- Nothing here measures coverage, capacity, outages or risk. FCC outage
  reports are presumed confidential and are not used.

## Not built

Coverage or subscription figures (the FCC portal's 2021 table waits for
the owner); licences (the FCC site refuses automated reading); named
carriers or sites; four-digit industries; county-level cells; any time
series.

## Acceptance for the next level (M6)

A reviewed gold set over real cells, checked by a person other than the
proposer.

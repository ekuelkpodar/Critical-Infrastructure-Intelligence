# Communications (`comms`)

Module: `cii/sectors/comms.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## What the module is

It has two parts. The first reads industry statistics the **economic
engine** holds from Census County Business Patterns, and looks up the
industry groups nearest the sector's networks. The second binds one FCC
table of fixed broadband coverage counts (below).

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

## FCC fixed broadband area table, June 2021

Source `fcc-opendata` (the FCC's open data portal, table `xvwq-qtaj`),
approved by the owner 2026-12-09 for **national and state rows only**. Each
row gives, for an area, a set of technologies, urban or rural, tribal or
not, and a speed, the population with no provider, one, two, or three or
more. No provider is named in the table.

- **It is old.** The portal says the data reflects June 2021 and points to
  a newer map, which refuses automated reading.
- **It overstates coverage.** It rests on provider filings that counted a
  whole census block as served if any part of it could be.
- **No small areas.** County, place, district, metropolitan and tribal-area
  rows are never requested, and an answer containing one is refused whole.
  Small-area counts of people with one provider or none would start to
  describe where service depends on a single company.
- **Two technology groupings of 63** are read: every technology together
  (`acfosw`) and every technology but satellite (`acfow`). They overlap and
  must not be added.
- The reading of the codes (a ADSL, c cable, f fiber, o other, s satellite,
  w fixed wireless; speed as least download megabits per second) is this
  module's; the table does not spell them out.

Analytics: `national-coverage-all-technologies`,
`national-coverage-without-satellite`, `national-coverage-at-25-mbps`,
`state-coverage-rows-by-state`, `coverage-rows-by-speed`. They list rows or
count rows held. Nothing is added up, compared or ranked.

On the build machine's candidates (fetched 2026-12-09; 2,478 rows: 56
national, 2,422 for 56 states and territories). National rows at speed 25,
every technology but satellite, as the FCC gives them:

| Category | No provider | One | Two | Three or more |
|---|---|---|---|---|
| rural, not tribal | 5,669,866 | 15,429,941 | 18,747,212 | 24,050,952 |
| urban, not tribal | 1,718,432 | 19,735,870 | 67,024,759 | 176,557,623 |
| rural, tribal | 440,411 | 667,457 | 539,224 | 500,231 |
| urban, tribal | 38,636 | 225,322 | 440,501 | 1,231,072 |

With satellite included the same rural, not tribal row reads 21,637 /
62,678 / 5,163,324 / 58,650,332, which is why both groupings are held.

## Read with care

- Coverage figures are June 2021, overstated by method, and unreviewed.
  They say nothing about any place, provider, network or outage.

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

Newer coverage figures (the FCC's current map refuses automated
reading); the other 61 technology groupings; any area smaller than a
state; subscription figures; licences (the FCC site refuses automated reading); named
carriers or sites; four-digit industries; county-level cells; any time
series.

## Acceptance for the next level (M6)

A reviewed gold set over real cells, checked by a person other than the
proposer.

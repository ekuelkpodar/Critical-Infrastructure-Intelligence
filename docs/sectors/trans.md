# Transportation Systems (`trans`)

Module: `cii/sectors/trans.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## Scope

Public-use aviation facilities. Rail, road, transit, maritime and pipeline
have no data.

## What the module adds

| Thing | Detail |
|---|---|
| Source bound | `bts`: the National Transportation Atlas Database layer "Aviation Facilities", which repeats FAA's airport facility records. Research use only |
| Entities | facilities as `facility`, identified by FAA's site number exactly as written (namespace `faa-site`) |
| Record schema | `aviation_facility`: the site number, the name and FAA's codes. Any other field is refused |
| Facts, all "as reported" | FAA location id, ICAO id, site type, ownership type, use, status, Part 139 type and carrier-service codes, NASP code, tower type, activation date, city, county, state, FAA data cycle date |
| Analytics | five, below |

## Analytics

`cii analytics trans <id> --db <store>` or
`GET /v2/sectors/trans/analytics/<id>`.

| Id | Question |
|---|---|
| `aviation-facilities-by-site-type` | facilities by site type |
| `aviation-facilities-by-ownership-type` | facilities by FAA's ownership type code |
| `aviation-facilities-by-tower-type` | facilities by tower type |
| `aviation-facilities-by-part-139-code` | facilities by Part 139 type code |
| `operational-public-use-airports` | airports FAA records as operational |

On the build machine's candidates (2026-12-08, Delaware, public-use only):
11 facilities, 10 airports and 1 heliport. Nine have no control tower on
record. Two carry a Part 139 type code.

## Read with care

- A Part 139 code is what FAA's record shows. It never says here that a
  rule applies to a facility, and a blank is not a finding that none does.
- "Operational" is FAA's status code in the data cycle held, not a
  statement that a facility is open today.
- Not read: position, elevation, runways, telephone numbers, fuel and
  services, lighting, inspection details, military landing flags.
- Private-use sites are left out: many carry a private person's name.
- Nothing ranks or compares facilities, and no link is made to another
  source's id for the same place.

## Not built

Runways; ports, rail, transit, road and pipeline datasets; traffic or
passenger figures; FAA, FRA, FMCSA, USCG and NHTSA sources (none reviewed);
any measure of capacity, dependency or resilience.

## Acceptance for the next level (M6)

A reviewed gold set over real records, checked by a person other than the
proposer.

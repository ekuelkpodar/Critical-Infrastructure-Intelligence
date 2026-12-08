# Water and Wastewater Systems (`water`)

Module: `cii/sectors/water.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## Scope

Public drinking-water systems, as EPA's Safe Drinking Water Information
System lists them. Wastewater and stormwater are in the profile and have no
data yet.

## What the module adds

| Thing | Detail |
|---|---|
| Source bound | `epa-sdwis`: the SDWIS bulk file on `echo.epa.gov`, research use only |
| Entity kind added | `water_system`, identified by EPA's PWSID |
| Facts, all "as reported" | system type, activity code, owner type code, population served, service connections, primary source code, ground or surface water code, wholesaler flag, school-or-daycare flag, primacy agency, primacy type, EPA region, snapshot quarter |
| Edges | none. The file gives no location beyond the primacy agency, and nothing is inferred |
| Analytics | five, below |

## Analytics

`cii analytics water <id> --db <store>` or
`GET /v2/sectors/water/analytics/<id>`.

| Id | Question |
|---|---|
| `systems-by-type` | systems by type |
| `systems-by-primary-source` | systems by primary water source |
| `systems-by-owner-type` | systems by owner type code |
| `active-community-systems` | community systems with activity code A |
| `community-systems-serving-10000-or-more` | community systems reported as serving 10,000 people or more |

On the build machine's candidates (2026-12-08, snapshot 2026Q3, Delaware
only): 1,362 systems; 439 community systems, 204 of them active; 21
community systems reported as serving 10,000 or more; 1,312 list ground
water as primary source. These are what the primacy agency reported.

## Deliberately not loaded

| In EPA's file | Why not |
|---|---|
| Administrative contact name, email, telephone, address | a person. The adapter builds records from named columns only, and a test checks none reaches the store |
| Violations and enforcement | a row is a primacy agency's report, with stages and corrections; loading it needs its own design so nothing reads as a finding |
| Which system sells water to which | a dependency between named systems; not for a public pilot |
| Site visits, lead and copper samples | not yet needed |
| Older quarterly snapshots | only the newest in the file is read |

## Not built

Wastewater (NPDES permits are in other ECHO files, not reviewed as a
target); water quality observations (USGS, not reviewed); treatment
technology; forecasting; any resilience analysis.

## Acceptance for the next level (M6)

A reviewed gold set over real SDWIS records, checked by a person other than
the proposer.

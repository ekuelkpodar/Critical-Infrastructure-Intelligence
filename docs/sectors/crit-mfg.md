# Critical Manufacturing (`crit-mfg`)

Module: `cii/sectors/crit_mfg.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## What the module is

It binds no source. It reads industry statistics the **economic engine**
holds from Census County Business Patterns, and asks the sector's
questions of them.

CISA describes the sector as four industries. The module looks them up as
NAICS subsectors:

| CISA's term | NAICS subsector |
|---|---|
| primary metals manufacturing | 331 |
| machinery manufacturing | 333 |
| electrical equipment, appliance and component manufacturing | 335 |
| transportation equipment manufacturing | 336 |

**That mapping is this module's reading, for finding statistics.** It is
not a classification by CISA or the Census Bureau. It does not say any
business belongs to the sector or that any rule applies to one.

## Analytics

`cii analytics crit-mfg <id> --db <store>` or
`GET /v2/sectors/crit-mfg/analytics/<id>`.

| Id | Question |
|---|---|
| `primary-metals-statistics` | the cell held for NAICS 331 |
| `machinery-statistics` | the cell held for NAICS 333 |
| `electrical-equipment-statistics` | the cell held for NAICS 335 |
| `transportation-equipment-statistics` | the cell held for NAICS 336 |
| `manufacturing-subsectors-by-employment-noise-flag` | all manufacturing subsectors, by how much noise the Bureau put on employment |

On the build machine's candidates (2026-12-09; Delaware, data year 2023):

| NAICS | Establishments | Mid-March employment (flag) | Annual payroll, $1,000 (flag) |
|---|---|---|---|
| 331 | 4 | 173 (H) | 13,621 (H) |
| 333 | 36 | 819 (G) | 59,432 (G) |
| 335 | 23 | 839 (G) | 91,081 (G) |
| 336 | 18 | 642 (J) | 46,783 (J) |

G, H and J are the Bureau's low, medium and high noise.

## Read with care

- These are counts by industry in one state for one year. No manufacturer
  or site is named, and the Bureau's terms forbid using the data to
  identify one. A cell is linked to nothing else in the store.
- Employment and payroll include noise the Bureau adds on purpose. A figure
  flagged N is absent, never zero.
- Only establishments with paid employees are counted.
- Nothing here measures capacity, dependency, concentration or risk.

## Not built

Named manufacturers or sites; EPA records for manufacturing sites (those
sources belong to the Chemical module); OSHA and export-control data (not
reviewed); county-level cells; any time series or comparison between years.

## Acceptance for the next level (M6)

A reviewed gold set over real cells, checked by a person other than the
proposer.

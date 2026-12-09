# Nuclear Reactors, Materials, and Waste (`nuclear`)

Module: `cii/sectors/nuclear.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## Scope

Licensed power reactor units, as the NRC lists them. **It is a list of
licences.** Nothing here describes a unit's condition, safety record,
output, or whether it is running today. Research reactors, units being
decommissioned, materials licensees and waste sites have no data.

## What the module adds

| Thing | Detail |
|---|---|
| Source bound | `nrc-adams`: the NRC page "List of Power Reactor Units" on `www.nrc.gov`. Research use only |
| Entities | units as `reactor_unit`, identified by the NRC docket number |
| Facts, all "as reported" | licence number, reactor type, owner or operator (the NRC's one column, not split into two roles), NRC region, and the state of the town the NRC measures the location from |
| Analytics | four, below |

The adapter reads one page and one table, found by the summary the NRC
gives it. It checks the column headings and refuses a page whose table has
changed. The page states no total and gives no date for a row.

## Analytics

`cii analytics nuclear <id> --db <store>` or
`GET /v2/sectors/nuclear/analytics/<id>`.

| Id | Question |
|---|---|
| `reactor-units-by-type` | units by reactor type |
| `reactor-units-by-nrc-region` | units by the NRC region that oversees them |
| `reactor-units-by-owner-or-operator` | units by the owner or operator the NRC names |
| `reactor-units-by-reference-town-state` | units by the state of the town the NRC measures from |

On the build machine's candidates (2026-12-09, the whole list): 95 units,
64 pressurized-water and 31 boiling-water. NRC region 2 has 35, region 3
has 22, region 1 has 20 and region 4 has 18. The owner or operator column
holds 29 different names.

## Read with care

- **The state is not the unit's state.** The NRC gives each location as a
  distance from a named town, and only that town's state is kept. A unit
  near a border can be measured from a town in the next state: three units
  are measured from Wilmington, Delaware, and Delaware has no reactor. The
  page does not give the unit's own state, so this module cannot count
  units per state.
- The list is whole, not a one-state pilot: Delaware has no unit.
- Units are counted, never ranked. A count by owner or operator says who
  holds licences, nothing about how any unit is run.
- Owner names are the NRC's spelling and are not matched to names in any
  other source.

## Not built

Positions and distances (deliberately dropped), emergency planning zones,
inspection findings, event reports, spent fuel, security and anything
safeguards-related: none is loaded and none will be. Research and test
reactors, decommissioning units, materials licensees and waste sites: no
source reviewed. The ADAMS document system could not be reached.

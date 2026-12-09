# Government Facilities (`gov-fac`)

Module: `cii/sectors/gov_fac.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## Scope

Counts from GSA's Inventory of Owned and Leased Properties: how many
assets GSA lists in each state or territory, by its owned-or-leased
indicator and by asset type. **Counts only.** No building, address,
position, occupant or contact is requested, stored or loaded, and none
will be.

## What the module adds

| Thing | Detail |
|---|---|
| Source bound | `gsa-buildings`: the data service GSA's own inventory app reads. Counts by state only, by the owner's decision; research use only |
| Entities | `property_count`, one per state, indicator and asset type that the service returned |
| Facts, all "as reported" | state code, owned-or-leased indicator (F federally owned, L leased), asset type, asset count |
| Analytics | four, below |

The adapter asks the service to do the counting. It refuses an answer that
carries anything beyond the three grouping values and a count, or whose
groups do not add up to the service's own total.

## Analytics

`cii analytics gov-fac <id> --db <store>` or
`GET /v2/sectors/gov-fac/analytics/<id>`.

| Id | Question |
|---|---|
| `gsa-owned-asset-counts` | counts of federally owned assets, by state and asset type |
| `gsa-leased-asset-counts` | counts of leased assets, by state and asset type |
| `gsa-count-groups-by-asset-type` | how many groups are held for each asset type |
| `gsa-count-groups-by-indicator` | how many groups are held for each indicator |

On the build machine's candidates (asked 2026-12-09): the service counts
14,827 assets, returned in 109 groups across 56 states and territories.
Every group's asset type is "BUILDING". Fifty-three groups carry indicator
F and 56 carry L. Adding the groups up by hand for this page gives 1,656
assets marked F and 13,171 marked L; the platform itself adds nothing up.

## Read with care

- A count says how many assets GSA lists. It says nothing about any
  building's use, occupants, condition or security.
- GSA's inventory is not the federal estate. Other agencies hold property
  it does not list. State, local and tribal facilities, schools and
  election sites are not in it at all.
- A leased count is a count of assets, not of leases; one asset can have
  several.
- A group the service did not return is absent here. That is not a count
  of zero in this store.
- Counts are as of the day asked; GSA updates the inventory weekly.
- Lists are in no meaningful order. Nothing is ranked or summed.

## Not built

Anything about a single site: names, addresses, positions, square
footage, lease dates, contacts. Not built and not planned. Counts below
state level. Election infrastructure and education facilities: no source
reviewed. The FEMA declarations and USAspending totals other modules hold
are not linked to this sector.

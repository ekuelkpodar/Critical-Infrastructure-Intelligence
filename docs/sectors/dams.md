# Dams (`dams`)

Module: `cii/sectors/dams.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## Scope

Summary counts from the Army Corps of Engineers' National Inventory of
Dams, for the nation and one pilot state (Delaware). **Counts only.** No
single dam is requested, stored or loaded: no name, position, owner name,
hazard potential classification, condition assessment, emergency-plan
status or risk note.

## What the module adds

| Thing | Detail |
|---|---|
| Source bound | `usace-nid`: the inventory's own summary endpoint. Summary counts only, by the owner's decision; research use only. The source states nothing about reuse |
| Entities | `dam_count`, one per context (nation or state), breakdown and category |
| Facts | context and context key as reported; which breakdown (total, purpose, owner, type, year); category and count as reported |
| Analytics | five, below |

The summaries also carry counts by hazard class and emergency-plan status,
an incident count and some percentages. The adapter never reads them into
a record; they remain only in the stored copy of the answer.

## Analytics

`cii analytics dams <id> --db <store>` or
`GET /v2/sectors/dams/analytics/<id>`.

| Id | Question |
|---|---|
| `dam-system-totals` | how many dam systems the inventory lists |
| `dam-counts-by-primary-purpose` | counts by primary purpose |
| `dam-counts-by-owner-category` | counts by owner category |
| `dam-counts-by-dam-type` | counts by dam type |
| `dam-counts-by-period-completed` | counts by the period the dam was completed in |

On the build machine's candidates (asked 2026-12-09):

| | Nation | Delaware |
|---|---|---|
| Dam systems listed | 92,663 | 83 |
| Owner category: private | 60,365 | 17 |
| Owner category: local | 18,641 | 15 |
| Owner category: state | 6,745 | 51 |
| Owner category: federal | 3,547 | 0 |
| Period completed: undetermined | 19,535 | 36 |

## Read with care

- A count says how many dam systems the inventory lists. It says nothing
  about the safety of any dam or of dams in a place.
- A dam can have more than one purpose, so purpose counts can add up to
  more than the total.
- Category names are the source's short labels, kept as given. For
  Delaware the source gives 80 under "gravity" and 0 under "earth", while
  the nation is mostly "earth". That is not corrected or explained here.
- "undetermined" for the period completed means the inventory gives no
  year. It does not mean a dam is new or old.
- A zero is the source's zero, kept as given.
- Only the nation and Delaware are held. A state not held is not a state
  without dams.
- Lists are in no meaningful order. Nothing is ranked or summed.

## Not built

Anything about a single dam, including a plain list of dams: the
inventory's per-dam record carries hazard, condition, emergency-plan and
position fields in every answer. Counts by hazard class or emergency-plan
status. Levees, navigation locks, hydropower licences (FERC), and anything
downstream of a dam: no source reviewed or no public source known.

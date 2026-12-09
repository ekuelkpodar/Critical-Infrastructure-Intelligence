# Emergency Services (`emerg`)

Module: `cii/sectors/emerg.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## Scope

Federal disaster declarations. **Nothing here describes a fire, police or
medical service, a dispatch system or any responder**: no such data is
held.

## What the module adds

| Thing | Detail |
|---|---|
| Source bound | `fema`: OpenFEMA "Disaster Declarations Summaries" v2. Statistical research only, under FEMA's terms |
| Entities | declarations as `disaster_declaration`, identified by FEMA's declaration string (for example `DR-1234-DE`) |
| Facts, all "as reported" | declaration type, incident type, title, declaration date, fiscal year, incident begin and end dates, the four program flags, tribal request, incident type codes, state, FEMA region, and the designated areas (county code, place code, name) |
| Analytics | five, below |

The source has one row per declaration and area. The adapter makes one
record per declaration and refuses a copy in which two rows of one
declaration disagree.

## Analytics

`cii analytics emerg <id> --db <store>` or
`GET /v2/sectors/emerg/analytics/<id>`.

| Id | Question |
|---|---|
| `declarations-by-incident-type` | declarations by FEMA's incident type |
| `declarations-by-declaration-type` | declarations by type (DR, EM, FM) |
| `declarations-by-fiscal-year` | declarations by fiscal year declared |
| `declarations-with-public-assistance` | declarations with the Public Assistance program on record |
| `major-disaster-declarations` | major disaster declarations, listed |

On the build machine's candidates (2026-12-09, Delaware): 26 declarations,
20 major disaster and 6 emergency. Incident types: Hurricane 10, Snowstorm
5, Severe Storm 4, Biological 2, Flood 2, and one each of Coastal Storm,
Drought and Winter Storm.

## Read with care

- A declaration is a federal decision that assistance is available. It is
  not a measure of harm, and a year or place without one was not thereby
  unaffected.
- A count per year is not a trend in hazards: what is declared also
  depends on law, policy and requests.
- FEMA's terms: statistical research or reporting only; never used to
  identify an individual or to decide anything about one; FEMA cannot
  vouch for the data after retrieval.
- Assistance registrations and claims, which concern people, are other
  datasets and are never read.

## Not built

Responder agencies, stations, staffing or dispatch (no source reviewed);
radio licences (the FCC site refuses reading); the National Risk Index
(`fema-nri`, not reviewed); any forecast or risk score.

## Acceptance for the next level (M6)

A reviewed gold set over real declarations, checked by a person other than
the proposer.

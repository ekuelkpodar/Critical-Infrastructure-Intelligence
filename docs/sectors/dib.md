# Defense Industrial Base (`dib`)

Module: `cii/sectors/dib.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## Scope

What the Department of Defense obligated in one fiscal year: in total, by
award category, by sub-agency, and its contract obligations by NAICS
industry code for the whole country. **This describes the buyer and the
kinds of thing it buys.** Nothing here describes a contractor, supplier,
program, product or site. No award and no recipient is ever read.

## What the module adds

The module binds no source. The economic engine owns `usaspending` and
holds each total as a `spending_total`; this module asks its questions of
them.

| Thing | Detail |
|---|---|
| Source consumed | `usaspending`, through the economic engine. Category totals only, by the owner's decision; research use only |
| Entities (the engine's) | `spending_total`, one per agency, award category, sub-agency or industry code and fiscal year |
| Facts, "as reported" | obligated amount; transaction count and latest action date (agency); award category; sub-agency name, abbreviation, transaction count and new award count; NAICS code and title. Each industry total also carries `request_scope`, the question that was asked, in this project's words |
| Schema | `award_category_reading`: which of USAspending's award categories this module reads as purchases from industry ("contracts", "idvs"). The reading is the module's own. `industry_group`: codes listed together by the digits they begin with, also the module's own choice |
| Analytics | ten, below |

## Analytics

`cii analytics dib <id> --db <store>` or
`GET /v2/sectors/dib/analytics/<id>`.

| Id | Question |
|---|---|
| `defense-agency-total` | the Department's obligations and transaction count for the year |
| `defense-obligations-by-award-category` | obligations by award category |
| `defense-contracts-obligations` | obligations in the category "contracts" |
| `defense-idvs-obligations` | obligations in the category "idvs" |
| `defense-obligations-by-sub-agency` | obligations by sub-agency |
| `defense-contract-totals-by-industry` | contract obligations for every industry code held |
| `defense-contract-totals-manufacturing` | codes beginning with 3 (NAICS 31-33) |
| `defense-contract-totals-professional-and-technical-services` | codes beginning with 54 |
| `defense-contract-totals-construction` | codes beginning with 23 |
| `defense-contract-totals-information` | codes beginning with 51 |

On the build machine's candidates (read 2026-12-09, fiscal year 2025):
USAspending gives the Department 502,051,648,041.67 in obligations over
4,516,912 transactions. By award category: contracts 492,122,147,407.16;
grants 9,498,853,331.55; other 426,878,248.96; direct payments
3,769,054.00; idvs 0.00; loans 0.00. Twenty-six sub-agencies are listed.
The site presents amounts in US dollars.

Industry totals (read the same day; contracts of award types A to D,
actions dated 2024-10-01 to 2025-09-30, all places): 927 industry codes
have a total. Of them 383 begin with 3 (manufacturing), 51 with 54, 30
with 23 and 47 with 51. No sum is computed and no code is ranked.

## Read with care

- An obligation is a commitment to pay, not a payment.
- The contracts total is not the size of the sector. It is what one
  department committed in one year, and it includes purchases that have
  nothing to do with military supply.
- A zero is the source's zero, kept as given. One sub-agency's total is
  negative; it is kept as given and not explained here.
- Figures change as agencies report and correct. These are the figures on
  the day read.
- Lists are in no meaningful order. Nothing is ranked.
- An industry code is the one recorded on a contract. It describes the
  purchase, not everything the seller does, and it is not a list of the
  sector's industries.
- A small industry total may rest on few awards. It must not be used to
  work out who received them.
- The source gave four amounts with no code and no title. They are not
  loaded, so the codes held do not cover every contract.
- The industry totals need not add up to the contracts total above: one is
  counted by fiscal year for the agency, the other by action date for
  awards the Department made.

## Not built

- Totals by product or service code.
- Totals by state or place. In a small state one cell can be one company,
  so this would need its own decision.
- Anything that names a recipient: awards, contractors, rankings. Not
  built and not planned.
- SAM registrations, CMMC, export-control lists and contract clauses: no
  source reviewed.

# Financial Services (`fin`)

Module: `cii/sectors/fin.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

Everything here is reported data for research. **Nothing is a rating, a
view on an institution's soundness, or investment advice**, and every
analytic's caveat says so.

## Scope

FDIC-insured depository institutions. The profile's other subsectors
(securities, insurance, payments, market infrastructure) have no data.

## What the module adds

| Thing | Detail |
|---|---|
| Source bound | `fdic-bankfind`: the FDIC's public API at `api.fdic.gov`, research use only |
| Entities | institutions as `organization`, identified by FDIC certificate number; top holders as `organization`, identified by Federal Reserve id |
| Predicate added | `HELD_BY`: the regulatory top holder the Federal Reserve assigns, as the FDIC repeats it. Not a statement of ownership share |
| Facts, all "as reported" | open or closed flag, institution class, primary federal regulator, chartering agency, charter number, established, insured and end dates, main office city and state, offices, specialization group, community-bank flag, Federal Reserve id, last update, total assets and total deposits (thousands of dollars, each kept with its report date) |
| Analytics | five, below |

## Analytics

`cii analytics fin <id> --db <store>` or
`GET /v2/sectors/fin/analytics/<id>`.

| Id | Question |
|---|---|
| `institutions-by-class` | institutions by FDIC class code |
| `institutions-by-primary-regulator` | institutions by primary federal regulator |
| `active-institutions-by-specialization` | open institutions by specialization group |
| `active-institutions-by-top-holder` | open institutions by regulatory top holder |
| `active-institutions-reporting-10bn-assets-or-more` | open institutions reporting $10 billion or more in total assets |

On the build machine's candidates (2026-12-08, Delaware main office only):
99 institutions, 15 open. Primary regulator: FDIC 45, OCC 43, FED 4, OTS 4,
STATE 3. Six open institutions report $10 billion or more for 09/30/2026.

## Read with care

- A regulator code says who supervises an institution. It never says which
  rules apply to it.
- A closed institution's figures and holder are those of its last report.
- The pilot is by main-office state. A bank chartered in Delaware may do
  most of its business elsewhere, so these are not figures about Delaware's
  economy.
- Two namespaces for one company are not linked: an FDIC top holder and,
  say, a CISA vendor of the same name are separate entities until a person
  proposes otherwise.

## Not built

Branch locations; financial time series; failures; SEC filings (the SEC
site refuses automated reading); Federal Reserve, FRED, CFPB, BEA and BLS
series (none reviewed); any forecast, exposure or systemic-risk measure.

## Acceptance for the next level (M6)

A reviewed gold set over real FDIC records, checked by a person other than
the proposer.

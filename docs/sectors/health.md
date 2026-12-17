# Healthcare and Public Health (`health`)

Module: `cii/sectors/health.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md).

**Nothing here is medical advice, an alert, or this project's view of a
product, firm or hospital.** Nothing identifies a patient.

## What the module adds

| Source | What is read | State |
|---|---|---|
| `openfda` (consumed from the recall engine since 2026-12-09; no longer bound here) | FDA recall enforcement reports for drugs, devices and food, and the firm each names. Every report FDA dated from 1 September to 30 November 2026 (1,113 drug and device reports; this module leaves the food ones to Food and Agriculture). Recall status and termination are never loaded | fetched and loaded as candidates |
| `cms-provider-data` | CMS's Hospital General Information for one pilot state: hospital type, ownership, emergency services, birthing-friendly designation, city, county, and CMS's overall star rating with its footnote. Research use only | fetched once and loaded as candidates: 13 hospitals with a Delaware address |

Hospitals are `facility` entities identified by CMS's own facility id
(namespace `cms-ccn`). No link is made to an EPA or any other id for the
same place.

## Analytics

`cii analytics health <id> --db <store>` or
`GET /v2/sectors/health/analytics/<id>`.

| Id | Question | Source |
|---|---|---|
| `hospitals-by-type` | hospitals by CMS's hospital type | CMS |
| `hospitals-by-ownership` | hospitals by ownership as CMS records it | CMS |
| `hospitals-by-emergency-services` | hospitals by whether CMS records emergency services | CMS |
| `hospitals-by-cms-overall-rating` | hospitals per CMS star rating | CMS |
| `recalls-by-classification` | drug and device recall reports by FDA's classification (food reports are counted by Food and Agriculture since 2026-12-10) | openFDA |
| `recalls-by-product-type` | drug and device recall reports by product type | openFDA |
| `recalls-by-firm` | drug and device recall reports by the firm each names | openFDA |

On the build machine's candidates (2026-12-08): 13 hospitals. Type: acute
care 6, psychiatric 5, Veterans Administration 1, children's 1. CMS records
emergency services for 9. CMS gives no overall rating for 6.

## Read with care

- The star rating is CMS's, copied with CMS's footnote. "Not Available" is
  CMS's answer for hospitals it does not rate. Hospitals are counted per
  rating and never ranked.
- Not read: street address, ZIP code, telephone number, and CMS's counts of
  measures a hospital did better or worse on.
- The list covers hospitals registered with Medicare, not every place of
  care. Being listed does not say which rules apply to a hospital.
- CMS's delivery network refused the collector's plain name. By the
  owner's decision, requests to CMS name both the Python library and the
  collector; see [source-review](../source-review/README.md).
- Being named in a recall report says nothing about fault.

## Not built

Other CMS datasets (nursing homes, dialysis, clinicians); HHS OCR breach
reports; CDC data; clinical trials; any measure of capacity, dependency or
resilience.

## Acceptance for the next level (M6)

A reviewed gold set over real records, checked by a person other than the
proposer.

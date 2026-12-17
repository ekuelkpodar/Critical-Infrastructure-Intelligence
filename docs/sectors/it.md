# Information Technology (`it`)

Module: `cii/sectors/it.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## Scope

Software, hardware, vendors and the publicly listed vulnerabilities that
name them. Subsectors in the profile: cloud and data centers, software,
internet naming and identity, hardware.

## What the module adds

| Thing | Detail |
|---|---|
| Sources bound | none |
| Sources consumed | `cisa-kev`, `nvd`, both owned by the cyber engine |
| Entity kinds added | none. Products, vendors and vulnerabilities already exist in the core and the cyber engine; a kind nothing mints would be an empty promise |
| Record schema | `cpe_name`: a CPE 2.3 formatted string split into its eleven attributes. Anything that is not exactly that is refused |
| Analytics | eight, below |

## Analytics

Run with `cii analytics it <id> --db <store>` or
`GET /v2/sectors/it/analytics/<id>`. Each answers from reviewed evidence
only; the command can include candidates, labelled.

| Id | Question | Rests on |
|---|---|---|
| `exploited-by-vendor` | exploited vulnerabilities CISA lists, by vendor | cisa-kev |
| `exploited-by-product` | the same, by product | cisa-kev |
| `exploited-critical-by-vendor` | those NVD scores CRITICAL under CVSS 3.1, by vendor | cisa-kev, nvd |
| `exploited-ransomware-by-vendor` | those CISA marks as used in ransomware campaigns, by vendor | cisa-kev |
| `exploited-by-weakness` | by the weakness type NVD assigns | nvd |
| `exploited-by-nvd-vendor` | by the vendor name in NVD's product identifiers | nvd |
| `exploited-by-nvd-product` | by the vendor and product in NVD's product identifiers | nvd |
| `exploited-by-nvd-part` | by the kind of product: application, operating system or hardware | nvd |

On the build machine's candidates (fetched 2026-12-17): 1,853 listed
vulnerabilities; 708 scored CRITICAL under 3.1; 366 marked as used in
ransomware campaigns. NVD lists 23,458 product identifiers for 1,851 of
them: 1,241 CVEs name an application, 912 an operating system and 2
hardware (a CVE can name more than one kind). For 55 CVEs NVD lists more
than the 100 identifiers read, so those are undercounted. NVD's vendor and
product names are not CISA's and are not matched to them. These are counts of catalog entries. They say nothing
about any system in use, and a vendor with more entries is not thereby less
secure.

## Not built, and why

| Capability in the brief | State | Blocked by |
|---|---|---|
| Cloud authorization intelligence | not built | FedRAMP Marketplace source not reviewed |
| Company and market intelligence | not built | SEC EDGAR not reviewed (fair-access policy to confirm) |
| Standards and control mapping | not built | NIST source not reviewed |
| AI, semiconductor and emerging-technology research | not built | no scientific engine; OpenAlex, arXiv and USPTO not in the registry |
| Matching listed products to what an organization runs | not built | needs private inventory data, which needs tenant isolation first |
| Grouping by CPE part or product | schema exists, no analytic | NVD's CPE list is stored as one fact per CVE; counting inside it needs a loader change in the cyber engine |

## Security constraints

Public, defensive reference data only. No exploit detail is held: NVD
descriptions and reference links are deliberately not kept. Nothing here
scans, probes or tests anything. No statement that a product, system or
organization is affected is ever generated.

## Acceptance for the next level (M6)

A gold set over the real KEV and NVD records, checked by a reviewer who is
not the proposer, with the analytics' answers scored against it. That needs
a second person.

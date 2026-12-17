# Food and Agriculture (`food-ag`)

Module: `cii/sectors/food_ag.py`, version 1. Maturity: see
[SECTOR_MATRIX](../SECTOR_MATRIX.md) (M3 from the code; M5 on the build
machine's data, all of it unreviewed).

## What the module is

It binds no source. It reads industry statistics the **economic engine**
holds from Census County Business Patterns, and looks up the industry
group nearest each stage of the sector.

**Nothing here is about farms.** County Business Patterns leaves crop and
animal production out, so there is no cell for either. The "agriculture"
cells cover forestry, fishing, hunting and support services only.

**Every group is broader than the stage it is read for.** A figure is about
the industry group, never about the sector's facilities.

| Stage | Industry group read | Why it is not the sector |
|---|---|---|
| food manufacturing, slaughter, feed manufacturing | food manufacturing (NAICS 311) | every kind of food and feed plant together; no stage can be told apart |
| beverage manufacturing | beverage and tobacco product manufacturing (NAICS 312) | tobacco with soft drinks, bottled water, breweries and wineries |
| wholesale distribution | merchant wholesalers, nondurable goods (NAICS 424) | grocery and farm products with paper, medicines, clothing, chemicals and petroleum |
| cold storage | warehousing and storage (NAICS 493) | every kind of warehouse; refrigerated storage is a small part |
| food retail | food and beverage stores (NAICS 445) | supermarkets with convenience, specialty and liquor stores; not food sold by general stores |
| food service | food services and drinking places (NAICS 722) | restaurants with caterers, cafeterias and bars |
| support for crop and animal production | support activities for agriculture and forestry (NAICS 115) | services to farms and to forestry; not the farms |
| agricultural production | agriculture, forestry, fishing and hunting, the covered part (NAICS 11) | forestry, fishing, hunting and support only; not a count of farms |

The matching is this module's reading, for finding statistics. It is not a
classification by CISA, USDA, FDA or the Census Bureau, and it does not say
any business belongs to the sector or that any rule applies to one.

## Analytics

`cii analytics food-ag <id> --db <store>` or
`GET /v2/sectors/food-ag/analytics/<id>`. One per group:
`food-manufacturing-statistics`,
`beverage-and-tobacco-manufacturing-statistics`,
`nondurable-goods-wholesale-statistics`,
`warehousing-and-storage-statistics`, `food-and-beverage-stores-statistics`,
`food-services-and-drinking-places-statistics`,
`agriculture-support-activities-statistics`,
`agriculture-forestry-fishing-covered-part-statistics`.

On the build machine's candidates (2026-12-09; Delaware, data year 2023).
The flag is the Bureau's noise flag for employment and for payroll: G low,
H medium, J high.

| Group | Establishments | Mid-March employment | Annual payroll, $1,000 | Flags |
|---|---|---|---|---|
| food manufacturing | 81 | 10,556 | 507,644 | G, G |
| beverage and tobacco product manufacturing | 29 | 375 | 9,402 | G, G |
| merchant wholesalers, nondurable goods | 438 | 11,475 | 1,858,079 | H, J |
| warehousing and storage | 97 | 6,794 | 262,598 | J, J |
| food and beverage stores | 639 | 11,488 | 343,290 | G, G |
| food services and drinking places | 2,230 | 41,291 | 1,041,678 | G, G |
| support activities for agriculture and forestry | 27 | 147 | 11,078 | H, H |
| agriculture, forestry, fishing and hunting (covered part) | 38 | 164 | 11,879 | H, H |

## FDA food recall reports

Read from the **recall engine**, which holds openFDA's enforcement reports
(moved there from the Healthcare module by the owner's decision,
2026-12-09). Three questions count the food reports held:
`food-recall-reports-by-classification`,
`food-recall-reports-by-voluntary-or-mandated`,
`food-recall-reports-by-firm-state`.

- **One window, not the recall list.** Every food report FDA dated from
  1 September to 30 November 2026 is held: 289, equal to FDA's own count
  for the window on the day asked. A count describes that window and
  nothing before or after it, and FDA revises reports.
- **Not an alert, and not a recall's status.** The source says its data
  must not be used for alerts; status and termination are never loaded.
- **FDA only.** Meat, poultry and egg products are recalled by the USDA
  and are not in it.
- No question counts by named firm. The state is the firm's address as
  FDA records it, not where a product was made or sold.

On the build machine's candidates (fetched 2026-12-17; 289 reports):
Class I 128, Class II 116, Class III 45. Voluntary, firm initiated 288;
FDA mandated 1.

## Read with care

- The recall counts cover three months of report dates and are
  unreviewed. One recall event can produce many reports, one per product,
  so a count of reports is not a count of events.

- Counts by industry group in one state for one year. No farm, plant,
  store or owner is named, and the Bureau's terms forbid using the data to
  identify one.
- No cell for crop or animal production exists in this source. That is not
  a count of zero farms.
- The wholesale and warehousing rows are mostly not food. Do not read them
  as the size of food distribution.
- Employment and payroll include noise the Bureau adds on purpose. A figure
  flagged N is absent, never zero.
- Nothing here measures production, supply, safety or risk.

## Not built

Farm counts or production (USDA NASS needs a key the owner registers);
named plants or establishments (the FSIS directory refuses automated
reading); USDA recalls of meat, poultry and egg products; four-digit
industries; county-level cells; any time series.

## Acceptance for the next level (M6)

A reviewed gold set over real cells, checked by a person other than the
proposer.

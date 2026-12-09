# Source review packets

> **Second round, 2026-12-07.** Five sources were re-read: EPA TRI, EPA ECHO,
> NVD, CMS Provider Data and BTS NTAD. Their packets are under "Second round"
> near the end. None of the five is changed in `sources.yaml`: each waits for
> the owner's decision. The older sections for TRI, ECHO, NVD, CMS and BTS
> above that heading are kept as first written and are superseded by it.

Prepared 2026-12-06 from the sources' own documentation pages, for the
project owner to decide on. **Nothing here is a decision.** Every source is
still `candidate` in `sources.yaml`. To approve one, read its section, follow
the links if you want to check, then make the edit shown under "If you approve".

Quotes are verbatim from the page named. "Not found" means the pages read did
not say; it does not mean no such term exists. The pages were read through an
automated reader, so check a quote against its page before relying on it.

## Summary

| Source | Docs readable | Key needed | Stated limit | Reuse terms found | Ready for your decision |
| --- | --- | --- | --- | --- | --- |
| CISA KEV | yes | no | none stated | CC0, explicit | **Yes** |
| openFDA | yes | yes (free) | 240/min, 120,000/day with key | CC0 with exceptions | **Yes** |
| EIA Open Data | yes | yes (free) | 5,000 rows per call; rate number not found | public domain, attribution asked | **Yes** |
| EPA FRS | yes | not stated | 25-mile search radius | none on the API pages | Partly: no terms found |
| EPA Envirofacts (SDWIS) | partly | not stated | requests under 15 minutes | none on the API page | Partly: table names and terms not found |
| EPA TRI | yes (re-read 2026-12-07) | no | requests under 15 minutes | none on the API page; rights already approved for research use | **Yes: endpoint to confirm** (see below) |
| EPA ECHO | yes (re-read 2026-12-07) | no | none stated for the bulk files | none on pages read; rights already approved for research use | **Yes: endpoint to confirm** (see below) |
| NVD | yes (browser, 2026-12-07) | optional (free) | 5 per 30 s without a key, 50 per 30 s with | public domain; a notice is asked | **Yes** |
| CMS Provider Data | yes (browser, 2026-12-07) | no | "no rate limits"; 1,500 rows per call | none found | Partly: no reuse statement found |
| BTS NTAD | partly (bts.gov refused; data portal read) | not stated | not found | "available for unrestricted public use" per dataset | Partly: reuse is clear, limits not found |

NVD, CMS and BTS were re-read on 2026-12-07 with a real browser session; see
"Second round" below. `www.bts.gov` still refused every request.

---

## CISA Known Exploited Vulnerabilities (`cisa-kev`)

- **Feed:** `https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json`
  (linked from https://www.cisa.gov/known-exploited-vulnerabilities-catalog). One file, no paging.
- **Key:** none mentioned.
- **Limits:** none stated.
- **Licence** (https://www.cisa.gov/sites/default/files/licenses/kev/license.txt): "The KEV database is
  distributed under the Creative Commons 0 1.0 License. You may use this data in any legal manner but note
  that information provided at any 3rd party links included in the KEV database are bound by the policies
  and licenses of those 3rd party websites."
- **Condition:** use "does not authorize you to use the CISA Logo or DHS Seal, nor should such use be
  interpreted as an endorsement by CISA or DHS."
- **Fields** (published JSON schema): `catalogVersion`, `dateReleased`, `count`, `vulnerabilities[]` with
  `cveID`, `vendorProject`, `product`, `vulnerabilityName`, `dateAdded`, `shortDescription`,
  `requiredAction`, `dueDate`, and optional `knownRansomwareCampaignUse`, `notes`, `cwes`.
- **Updates:** when entries change, typically on weekdays (mirror README at github.com/cisagov/kev-data).
- **Adapter:** written (`src/cii/adapters/cisa_kev.py`), tested on a synthetic file only. Never run live.

If you approve, in `sources.yaml`:
```yaml
status: verified, rights_status: approved, rate_policy: "none stated; one file per refresh",
notes: "CC0 per CISA licence file, read <date>. No CISA logo or implied endorsement. Third-party links keep their own terms."
```

## openFDA (`openfda`)

- **Host:** `api.fda.gov` ("openFDA requires you to use `https://api.fda.gov` for all queries",
  https://open.fda.gov/apis/authentication/).
- **Key:** "An API key is required to make calls to the openFDA API. The key is free of charge." The same
  page also lists limits for calls with no key.
- **Limits:** "With an API key: 240 requests per minute, per key. 120,000 requests per day, per key."
  Without: "240 requests per minute, per IP address. 1,000 requests per day, per IP address."
- **Licence** (https://open.fda.gov/terms/): "Unless otherwise noted, the content, data, documentation,
  code, and related materials on openFDA is public domain and made available with a Creative Commons CC0
  1.0 Universal dedication."
- **Exceptions:** "Some data on openFDA may not be public domain." GMDN device terms are licensed from
  The GMDN Agency and may not be extracted for commercial services without its licence.
- **Use limits on recall data** (enforcement pages): "This data should not be used as a method to collect
  data to issue alerts to the public, nor should it be used to track the lifecycle of a recall."
- **Updates:** weekly.
- **Not found:** the enforcement endpoint pattern and response envelope (on sub-pages not read).

The recall-data caution matters for this product: an alert feature built on openFDA enforcement
records would go against the source's own guidance. If you approve, record that in `notes`, and
exclude GMDN fields.

## EIA Open Data (`eia`)

- **Host:** `api.eia.gov`; pattern `https://api.eia.gov/v2/{route}/data?api_key=...` with `data[]`,
  `facets[...][]`, `frequency`, `start`, `end`, `offset`, `length`
  (https://www.eia.gov/opendata/documentation.php).
- **Key:** required, free. Bulk files at `www.eia.gov/opendata/bulk/` need none.
- **Limits:** "EIA's API limits its data returns to the first 5,000 rows responsive to the request."
  A per-second and per-hour throttle is mentioned; no number was found.
- **Reuse** (https://www.eia.gov/about/copyrights_reuse.php): "U.S. government publications are in the
  public domain and are not subject to copyright protection. You may use and/or distribute any of our data."
- **Attribution asked:** "Source: U.S. Energy Information Administration (Oct 2008)" style, with date.
- **Condition** (API terms): "You may not modify or falsely represent content accessed through the API
  and still claim the source is the EIA."

## EPA Facility Registry Service (`epa-frs`)

- **Now read from EPA's bulk file on `echo.epa.gov`** (see "FRS adapter" below). What follows describes
  the FRS web service, which is no longer used or allowlisted.
- **Host:** `ofmpub.epa.gov`; example
  `https://ofmpub.epa.gov/frs_public2/frs_rest_services.get_facilities?state_abbr=VA&...&output=JSON`
  (https://www.epa.gov/frs/frs-api).
- **Key:** not stated. **Limits:** "The maximum search radius is 25 miles." No row or rate limit found.
- **Fields:** `RegistryId`, `FacilityName`, `LocationAddress`, `CityName`, `CountyName`, `StateAbbr`,
  `ZipCode`, `Latitude83`, `Longitude83`; program fields `ProgramSystemAcronym`, `ProgramSystemId`.
- **Terms:** none on the API pages. See the general EPA note below.
- **Open:** the JSON envelope is not documented on the page; an adapter needs one real response or the
  2014 PDF guide to be written correctly.

## EPA Envirofacts: SDWIS and TRI (`epa-sdwis`, `epa-tri`)

- **Host:** `data.epa.gov`; pattern
  `https://data.epa.gov/dmapservice/[table]/[column][operator][value]/[first]:[last]/[format]`
  (https://www.epa.gov/enviro/envirofacts-data-service-api).
- **Limits:** "The service currently limits requests to being completed in under 15 minutes." Page with
  `first:last`.
- **Not found:** SDWIS and TRI table names (the SDWIS model page returned 404), key requirement, terms.
- **TRI basic files:** CSV downloads with "the 100 most-used data fields"; no download URL or field list
  on the page. Facilities "may revise previous years' TRI submissions".

## EPA ECHO (`epa-echo`)

- Services are "available through a simple URL HTTP link" in "XML, JSON, or JSONP formats"
  (https://echo.epa.gov/tools/web-services). The endpoint host and parameters were not in the text read;
  `echodata.epa.gov` in the registry is from memory and unconfirmed.
- "To download a large volume of data, please use the ECHO Data Downloads." Bulk files are weekly zips of CSV.
- **Data quality:** "information for larger facilities is much more complete than that for smaller
  facilities"; quality before November 2000 "should be considered unknown".
- **Terms:** none found on the pages read.

## General EPA note

https://www.epa.gov/web-policies-and-procedures/epa-disclaimers: "These documents may be freely
distributed and used for non-commercial, scientific and educational purposes." and "Individual documents
on the EPA website may have different copyright conditions." The page says its statements "do not
necessarily apply to any particular work". Geospatial data "is by default in the public domain".

**This is the point to think about before a paid product.** The general page speaks of non-commercial
use, and no EPA API page read gives a data licence. Federal works are generally not copyrightable, but
I did not find EPA saying so for these datasets. For commercial reuse, ask EPA or a lawyer rather than
rely on my reading.

## Second round (2026-12-07)

Read from the sources' own pages on 2026-12-07. NVD and CMS pages only render
in a browser, so they were read with one. To check an endpoint I made at most
two small requests to it and kept nothing: that is reading documentation, not
collection. **Nothing here is a decision.**

### NVD (`nvd`): ready for a decision

- **Endpoint:** "Base URL https://services.nvd.nist.gov/rest/json/cves/2.0"
  (https://nvd.nist.gov/developers/vulnerabilities). It answered one request
  for one record.
- **Key:** optional. "API keys are passed in the request header" as `apiKey`.
  A key is requested by email and tied to one address.
- **Limits:** "The public rate limit (without an API key) is 5 requests in a
  rolling 30 second window; the rate limit with an API key is 50 requests in
  a rolling 30 second window." Also: "It is recommended that users \"sleep\"
  their scripts for six seconds between requests", updates "No more than once
  every two hours", and "The maximum allowable range when using any date
  range parameters is 120 consecutive days."
  (https://nvd.nist.gov/developers/start-here)
- **Reuse:** "All NIST publications are available in the public domain
  according to Title 17 of the United States Code".
- **Asked of users:** to "display the following notice prominently within the
  application: \"This product uses the NVD API but is not endorsed or
  certified by the NVD.\"" And: "If you modify the content accessed through
  the API, you may not attribute the source as the NVD."
  (https://nvd.nist.gov/developers/terms-of-use)
- **What approval would commit us to:** showing that notice on the console
  and in API answers; one requestor, at least six seconds between requests;
  keeping NVD content unmodified where it is attributed to NVD.
- **What it would add:** severity scores and affected-product identifiers
  for the CVEs that CISA KEV lists. A pilot would ask only for KEV's CVEs.
- **If you approve:** `status: verified`, `rights_status: approved`; I add
  the notice and write the adapter.

### EPA ECHO (`epa-echo`): rights approved; endpoint to confirm

- **Endpoint proposed:** the weekly bulk files on `echo.epa.gov`, the host
  the FRS file already comes from:
  `https://echo.epa.gov/files/echodownloads/echo_exporter.zip` ("ECHO
  Exporter (ZIP) (392 MB)": "more than 1.5 million regulated facilities in
  one zip file", "Over 130 data fields", "updated weekly") and
  `.../case_downloads.zip` (enforcement cases)
  (https://echo.epa.gov/tools/data-downloads). Not downloaded.
- **Registry correction needed:** `sources.yaml` lists `echodata.epa.gov`,
  which was from memory. The confirmed host is `echo.epa.gov`.
- **Limits:** none stated for the files. EPA says to use the downloads, not
  the web services, for volume. Our own six-day wait would apply.
- **Data quality, in EPA's words:** "the data quality before November 2000
  has not been assessed and should be considered unknown."
- **Care needed:** enforcement and compliance records describe allegations
  and stages. They would load as candidates that say what a record states
  and at what stage, never that a facility violated anything.
- **If you confirm:** hosts become `[echo.epa.gov]`, `status: verified`; the
  research-use limit stays. The exporter joins to the FRS facilities already
  held by registry id.

### EPA TRI (`epa-tri`): rights approved; endpoint to confirm

- **Endpoint proposed:** Envirofacts on `data.epa.gov`, in the documented
  form `https://data.epa.gov/dmapservice/[table]/[column]/[operator]/[value]/[first]:[last]/[format]`
  (https://www.epa.gov/enviro/envirofacts-data-service-api). Two tables
  answered one small request each: `tri.tri_facility` (identity, parent
  company, `epa_registry_id`) and `tri.tri_reporting_form` (one row per
  chemical report). The table names came from trying them; I did not find a
  page that lists them, so treat them as observed, not documented.
- **Limit:** "The service currently limits requests to being completed in
  under 15 minutes." Paged with `first:last`.
- **Not confirmed:** which table holds release quantities, and its fields.
  An adapter for quantities needs that first.
- **Care needed:** facilities "may revise previous years' TRI submissions",
  so a figure is a report as of a fetch date. A reported release is not a
  violation.
- **If you confirm:** hosts `[data.epa.gov]`, `status: verified`; a first
  adapter would cover facility identity and which chemicals each pilot
  facility reported, not quantities.

### CMS Provider Data (`cms-provider-data`): no reuse statement found

- **Endpoint:** `https://data.cms.gov/provider-data/api/1/datastore/query/{dataset id}/0?offset=N`;
  the catalogue of 239 datasets is at
  `.../api/1/metastore/schemas/dataset/items`. Both forms are in CMS's own
  FAQ or answered one request (https://data.cms.gov/provider-data/about).
- **Key:** "The Provider Data Catalog API does not require an API key".
- **Limits:** "No, there are no rate limits or restrictions on the PDC API.
  If your application requires a large number of API calls or expects to
  receive a high volume of data, please consider contacting the PDC support
  team". Each call returns "a maximum of 1,500 entries".
- **Reuse:** not found. All 239 catalogue entries have `accessLevel: public`
  and an empty `license` field. CMS is a federal agency, so its works are
  generally not copyrightable, but I did not find CMS saying so here.
- **Candidates for a pilot:** "Hospital General Information" (`xubh-q36u`).
- **Decision needed from you:** whether "public, no licence stated, federal
  agency" is enough for research use, as you decided for EPA.

**Approved by the owner 2026-12-08; adapter built; first fetch refused, second run live:**

- The adapter asks once for the hospitals of one state from "Hospital
  General Information" (`xubh-q36u`), eleven named columns, no key. Street
  address, ZIP code, telephone number and the per-measure "better" and
  "worse" counts are not requested.
- `cii collect ds-cms-provider-data --live` got **HTTP 403 "Access
  Denied"** from the site's delivery network. Nothing was stored and
  nothing is loaded. The same address answers a client that calls itself
  curl or Python-urllib, and refuses one that calls itself
  `cii-collector/0.1`, the collector's own name.
- I did not change how the collector names itself to get past that. How
  this project identifies itself to a site that refused it is the owner's
  decision. CMS's FAQ offers a support team for questions about use.
- **Owner's decision, 2026-12-08** ("name both the library and the tool"):
  requests to CMS are sent as `Python-urllib/<version> cii-collector/0.1`.
  Both parts are true. The collector refuses any adapter whose client name
  leaves `cii-collector` out, and a test holds that.
- With that name, one request was answered: 13 hospitals, the count CMS
  gave and the rows it carried. Loaded as 116 candidates, all unreviewed.
  Six of the 13 have "Not Available" as CMS's overall rating.
- Two small requests made while writing the adapter (two rows, then one)
  confirmed the column names. Nothing from them was kept. Five one-row
  requests were also made to find which client names the site refuses.

### BTS NTAD (`bts`): reuse is clear; limits not found

- **What it is:** "a collection of national geospatial datasets of modal and
  intermodal transportation facilities and networks" (https://geodata.bts.gov/).
- **Reuse, stated on each dataset read (3 of 3):** "This NTAD dataset is a
  work of the United States government as defined in 17 U.S.C. § 101 and as
  such are not protected by any U.S. copyrights. This work is available for
  unrestricted public use."
- **Endpoint:** the portal's catalogue answered at
  `https://geodata.bts.gov/api/search/v1/collections/dataset/items`. Each
  dataset is then served from an ArcGIS feature service whose host I have
  not confirmed, so the allowlist cannot be written yet.
- **Not found:** rate limits; any terms page. `www.bts.gov` refused every
  request, including from a browser.
- **Decision needed from you:** approve the rights now (they are stated) and
  let me confirm the feature-service host for one named dataset, or wait.

**Approved by the owner 2026-12-08 and run live once:**

- **Host confirmed:** the BTS catalogue lists "Aviation Facilities" at
  `services.arcgis.com/xOi1kZaI0eWDREZv/.../NTAD_Aviation_Facilities/FeatureServer`.
  That host is Esri's, shared by many publishers; the allowlist can only
  name the host, so the adapter fixes the path to this one layer. The
  layer's own text repeats the "unrestricted public use" statement.
- **Limits:** none found; the layer says at most 2,000 rows per call.
- Two requests, two seconds apart: a count, then the rows. Pilot: Delaware,
  public-use facilities only. The service counted 11 and sent 11.
- 17 named columns of FAA's codes, loaded as 139 candidates. Not asked for:
  position, elevation, telephone numbers, fuel and services, lighting,
  inspection details, military landing flags, geometry. Private-use sites
  are left out because many carry a private person's name.
- One of the 11 is a military airfield that FAA lists as public-use. It is
  kept as FAA lists it, with its ownership code and nothing more. The owner
  confirmed this on 2026-12-09 ("keep Dover as FAA lists it").
- While writing the adapter I read the catalogue entry and the layer's
  field list, and asked for the count and two rows. Nothing was kept.

### After the decisions of 2026-12-08 ("approve NVD and confirm ECHO")

NVD adapter, **run live once** on 2026-12-08:

- Two requests (`hasKev`, pages of 2,000), six seconds apart, no key: 19.7 MB.
  1,815 CVEs came back; all 1,814 CVEs in the held KEV copy are among them.
- Every one has at least one CVSS metric, a weakness type and CPE strings.
  Metrics by version: 3,068 of v3.1, 990 of v2.0, 126 of v4.0, 63 of v3.0.
  A CVE often carries several (different versions, and NVD's own next to
  another source's); all are kept and none is chosen. 53 CVEs list more
  than 100 CPE strings; the first 100 are kept with the full count.
- Kept as given: ids, dates, NVD's status word, CVSS metrics, CWE ids,
  vulnerable CPE strings. Left out on purpose: descriptions and reference
  links (reference lists can point at exploit material).
- Loaded as 16,432 candidate facts on the same vulnerability entities KEV
  lists. A score describes a vulnerability; it says nothing about any system.
- NVD's notice is shown in the console footer and in every API answer.
  The collector will not ask NVD again within two hours.

ECHO adapter, **run live once** on 2026-12-08:

- One request for `echo_exporter.zip`: 448,811,657 bytes, stored whole
  under its hash. Columns matched EPA's column list of 2025-07-16.
- Pilot records: Delaware facilities with `TRI_FLAG` = Y: 52. All 52 are
  among the 196 FRS pilot facilities (EPA's flag covers the most recent
  TRI reporting year only, so it is the narrower set).
- Kept as given: inspection, informal-action, formal-action and penalty
  counts, last dates, total penalties, quarters in noncompliance, and
  EPA's compliance status word. Of the 52: 31 "No Violation Identified",
  4 "Violation Identified", 4 "Significant Violation", 13 blank.
  "Significant Violation" is not among the values EPA's column list gives
  for that field; it is kept as the file has it.
- Loaded as 500 candidate facts on the FRS facility entities, every one
  named "..._as_reported". No enforcement event, violation or permit is
  asserted as an entity or edge: a summary count does not identify one.
  A status word is what EPA's systems record at the time of the file; it
  is not a finding by this platform.

ECHO enforcement cases, **run live once** on 2026-12-08 (same confirmed host):

- One request for `case_downloads.zip` (EPA's ICIS FE&C file): 81,891,963
  bytes. Tables and columns matched EPA's download summary.
- Pilot records: federal cases naming a facility in Delaware that has an
  FRS registry id: 722 cases, fiscal years 1977 to 2027, naming 524
  facilities, 60 of them among the 196 FRS pilot facilities. 656 are
  "Administrative - Formal" and 66 "Judicial"; all are EPA-led (state-led
  cases are not in this file).
- Read per case: type, status and its date, fiscal year, EPA's outcome
  wording, total penalty assessed, milestones with dates, law sections
  cited, and conclusions. **Not read:** the case name, the defendants
  table and the free-text summary, because a case can name a private
  person. A case is identified by its number.
- Loaded as 10,652 candidates. A facility is `NAMED_IN` a case, which says
  nothing of fault. The outcome (`DISPOSED_AS`) attaches to the case, never
  to a facility. Nothing is asserted as alleged or found against a
  facility: the file does not say that per facility. Outcomes include
  "EPA Did Not Pursue" (11) and "Combined With Another Case(s)" (6); 159
  cases have no outcome recorded.
- Dates in ECHO's files are MM/DD/YYYY (checked on this file: no first
  field above 12). They are stored as given and read as dates only for
  the changes report.

## Third round (2026-12-08): Water, Financial Services, Information Technology

Read with a browser session on 2026-12-08. Nothing in `sources.yaml` is
changed by this round; each item waits for the owner.

| Source | Docs readable | Key needed | Stated limit | Reuse terms found | Ready for your decision |
| --- | --- | --- | --- | --- | --- |
| EPA SDWIS, as published on ECHO | yes | no | none stated; file is 457 MB, refreshed quarterly | none on the pages read (same as the other EPA files) | **Approved 2026-12-08** |
| FDIC BankFind | yes | "currently not required" | 10,000 records per call; no rate number found | none found | Partly: no reuse statement found |
| FedRAMP Marketplace | yes | n/a | n/a | disclaimers and a trademark rule; no data licence | **No**: no data file or API found |
| SEC EDGAR | **no**: every page refused | n/a | not read | not read | **No**: cannot be read from here |

### EPA SDWIS (`epa-sdwis`): the drinking-water file on ECHO

- **What changed since the first round:** the Envirofacts route
  (`data.epa.gov`) never gave table names. EPA also publishes SDWIS as a
  bulk file on ECHO, the host you already confirmed for FRS and ECHO.
- **File:** `https://echo.epa.gov/files/echodownloads/SDWA_latest_downloads.zip`,
  listed on https://echo.epa.gov/tools/data-downloads as "SDWIS Dataset
  (ZIP) (457 MB) ... National download of Safe Drinking Water Act data
  compiled from the latest refresh of Safe Drinking Water Information System
  (SDWIS) in ECHO. This dataset is updated quarterly."
- **Tables** (https://echo.epa.gov/tools/data-downloads/sdwis-download-summary):
  `SDWA_PUB_WATER_SYSTEMS`, `SDWA_FACILITIES`, `SDWA_GEOGRAPHIC_AREAS`,
  `SDWA_SERVICE_AREAS`, `SDWA_SITE_VISITS`, `SDWA_VIOLATIONS_ENFORCEMENT`,
  `SDWA_EVENTS_MILESTONES`, `SDWA_LCR_Samples`, `SDWA_PN_VIOLATION_ASSOC`,
  and two reference tables. "Each row describes a public water system in a
  particular quarter, and is uniquely identified by the values of the key
  fields SUBMISSIONYEARQUARTER and PWSID."
- **Columns a pilot would read** from `SDWA_PUB_WATER_SYSTEMS`: `PWSID`,
  `PWS_NAME`, `PRIMACY_AGENCY_CODE`, `EPA_REGION`, `PWS_ACTIVITY_CODE`,
  `PWS_TYPE_CODE` (CWS, TNCWS, NTNCWS), `OWNER_TYPE_CODE`,
  `POPULATION_SERVED_COUNT` ("estimated average daily population served"),
  `PRIMARY_SOURCE_CODE` (GW, GWP, SW, SWP, GU, GUP), `GW_SW_CODE`,
  `SERVICE_CONNECTIONS_COUNT`, `IS_WHOLESALER_IND`. These are four of the six
  facts the Water profile asks for.
- **Columns that must never be read:** `ADMIN_NAME` ("usually a person's
  name"), `EMAIL_ADDR`, `PHONE_NUMBER`, `PHONE_EXT_NUMBER`,
  `ALT_PHONE_NUMBER`, and the address fields of the administrative contact.
  The adapter would name the columns it reads and ignore the rest, as the
  case adapter does.
- **Caution for the violations table:** a row is what a primacy agency
  reported to EPA. It would be loaded, if at all, in a later step and only
  as "as reported", never as a finding. `SELLER_PWS_NAME` in the facilities
  table describes which system sells water to which: a dependency between
  named systems. I would leave it out of a public pilot.
- **Reuse:** none found on the pages read, as with FRS and ECHO.
- **Decision needed from you, two parts:**
  1. Approve `epa-sdwis` on the same terms as the other EPA files (research
     use only) with host `echo.epa.gov`, replacing `data.epa.gov`.
  2. Keep `epa-sdwis` as its own source, bound by a new Water module. This
     avoids the ownership question (BACKLOG A1) entirely: Water would own
     its source and Chemical keeps FRS and ECHO.

If you approve, in `sources.yaml` for `epa-sdwis`:
```yaml
status: verified, rights_status: approved, hosts: [echo.epa.gov], access: public_bulk,
use_limit: "non-commercial research and internal use only; commercial use needs confirmation from EPA or counsel",
update_cadence: "documented: quarterly"
```

**Approved by the owner 2026-12-08 and run live once:**

- One request for `SDWA_latest_downloads.zip`: 558,010,511 bytes (the page
  says 457 MB). `SDWA_PUB_WATER_SYSTEMS.csv` had every documented column
  the adapter names.
- Pilot records: systems whose primacy agency is Delaware, newest snapshot
  in the file (2026Q3): 1,362 systems. 669 transient non-community, 439
  community, 254 non-transient non-community. Activity code A for 455, I
  for 709, N for 198; the codes are copied, and EPA's reference table says
  what each means.
- Loaded as 19,003 candidates, facts only. No edge is asserted: the file
  gives no location for a system beyond its primacy agency.
- Not read, checked by a test: administrative contact names, emails,
  telephone numbers, addresses, organization names. Not read at all: the
  violations, site-visit, sample and facilities tables.
- A second fetch is not attempted for thirty days; the file changes
  quarterly.

### FDIC BankFind (`fdic-bankfind`): no reuse statement found

- **Endpoint:** the registered host `banks.data.fdic.gov` now redirects to
  `https://api.fdic.gov/banks/docs/`; the API is served under `/banks`
  (`/institutions`, `/locations`, `/history`, `/failures`, `/summary`,
  `/sod`, `/financials`, `/demographics`). The OpenAPI file calls itself
  "FDIC Bank Data API (Beta)", version 0.1.0.
- **Key:** "Users are currently not required to register and obtain a
  unique 'key' to use with every query submitted to our API."
- **Limits:** per call, "Default is 10 and maximum is 10,000." No rate
  number found.
- **Reuse:** not found. The site policy page speaks only of linked sites:
  "External sites may contain information that is copyrighted with
  restrictions on reuse." The data is described as "FDIC's publicly
  available bank data". The FDIC is a federal agency, but I did not find it
  saying the data may be reused.
- **Decision needed from you:** the same question as CMS: is "public, no
  licence stated, federal agency" enough for research use. If yes, the host
  becomes `api.fdic.gov` and a pilot would read `/institutions` only.

**Approved by the owner 2026-12-08 and run live once:**

- One request to `api.fdic.gov/banks/institutions` for institutions whose
  main office is in Delaware, 22 named fields, no key. The response said 99
  institutions and carried 99: 15 open, 84 closed. I have not checked 99
  against another FDIC count.
- Field definitions matched FDIC's `institution_properties.yaml`. Dates
  come as MM/DD/YYYY and are stored as given. Assets and deposits are in
  thousands of dollars with a report date (09/30/2026 for open
  institutions; a closed institution's last report otherwise).
- Loaded as 1,750 candidates. The regulatory top holder is an edge
  (`HELD_BY`) to an organization identified by its Federal Reserve id; the
  FDIC writes 0 or nothing where there is none, and no holder is invented.
- Not requested: street address, web address, ZIP code.

### FedRAMP Marketplace (`fedramp`): no data file or API found

- **Host changed:** `marketplace.fedramp.gov` redirects to
  `https://www.fedramp.gov/marketplace/products/`.
- **How the page gets its data:** I watched every request the page made. It
  loaded only its own script bundles; no JSON, CSV or API call. The listings
  are built into the site's scripts, so there is nothing documented to
  fetch, and reading listings out of script bundles would be scraping an
  interface nobody has promised to keep.
- **Terms** (https://www.fedramp.gov/disclaimers): "The FedRAMP name and the
  FedRAMP logo are the property of the General Services Administration (GSA)
  and may not be used without GSA's express, written permission." Content
  naming a product "does not constitute endorsement, recommendation, or
  favoring by the General Services Administration."
- **Not found:** a data licence, a download, an API, a rate limit.
- **My advice:** do not approve. If a published data file exists (FedRAMP
  keeps repositories on GitHub), point me at it and I will read its terms.

### SEC EDGAR (`sec-edgar`): could not be read

- Every page (`/os/accessing-edgar-data`, the API page, developer resources,
  privacy) answered 403 with: "Automated access to our sites must comply
  with SEC.gov's Privacy and Security Policy. Please visit
  www.sec.gov/developer for more developer resources and Fair Access
  guidelines."
- The SEC is known to ask automated clients to identify themselves with a
  contact address. That would mean sending your name or email with every
  request, which I will not do unless you ask.
- **Decision needed from you:** read the fair-access page yourself, and if
  you want EDGAR, say which contact address a client may send.

## Fourth round (2026-12-09): the rank-2 sectors

Asked to build the next sector. Every remaining sector is blocked on a
source decision, so this round reads the nearest source of each rank-2
sector. **Nothing here is a decision**, and none of the four is changed in
`sources.yaml`. Pages were read with a browser; nothing was fetched from
any data endpoint.

| Source | Sector it would serve | Could be read? | Ready for a decision? |
|---|---|---|---|
| Census County Business Patterns | Critical Manufacturing, Commercial Facilities | yes | yes |
| USACE National Inventory of Dams | Dams | partly | approved for a narrow inventory (no reuse statement found); summary counts only; adapter built and run 2026-12-09 |
| USDA FSIS inspection directory | Food and Agriculture | no (HTTP 403) | no |
| FCC licence downloads | Communications | no (HTTP 403) | no |

### Census County Business Patterns (`census-cbp`): ready for a decision

- **What it is:** "annual statistics for businesses with paid employees
  ... at a detailed geography and 2- through 6-digit NAICS industry level":
  "the number of establishments, employment during the week of March 12,
  first quarter payroll, and annual payroll"
  (https://www.census.gov/data/developers/data-sets/cbp-zbp/cbp-api.html).
  These are counts by industry and place. No establishment is named:
  "Precautions are taken to avoid disclosing the operations of an
  individual employer."
- **Two ways in.** The API: "All data queries to the Census Data API now
  require an API key." The bulk files: "To download full datasets, visit
  our FTP Server"; the 2023 state file answered a header request at
  `https://www2.census.gov/programs-surveys/cbp/datasets/2023/cbp23st.zip`
  (11.1 MB, last modified 2025-06-26). No key. I did not download it.
- **Terms** (API terms of service,
  https://www.census.gov/data/developers/about/terms-of-service.html):
  - "users will not use these data, alone or in combination with any other
    Census or non-Census data, to identify any individual person,
    household, business or other entity".
  - API users "should display the following notice prominently": "This
    product uses the Census Bureau Data API but is not endorsed or
    certified by the Census Bureau." This is written for the API; the bulk
    file is not the API.
  - Citation page: users "should cite the Census Bureau as the source of
    the original data only."
- **Not found:** a plain statement that the bulk files may be reused
  without restriction; any rate limit for `www2.census.gov`. The record
  layout page refused the reader, so column names are not yet confirmed.
- **What this project would have to hold to:** state-level counts only in a
  pilot; never joined to a named facility or firm; suppressed or flagged
  cells kept as the Bureau marks them, never filled in.
- **Shape if approved.** Two sectors list this source and a source has one
  owner, so it would be bound once, in an economic engine (one of the
  planned engines), and Critical Manufacturing would consume it. Commercial
  Facilities could follow on the same data.
- **If you approve:** host `www2.census.gov`, bulk file only, research use.

**Approved by the owner 2026-12-09 and run live once:**

- One request for `cbp23st.zip`, stored whole under its hash. No key.
- **Layout.** The Bureau's newest published state layout is for 2020
  (`.../records-layouts/2020_record_layouts/state-layout-2020.txt`); none
  was found for 2023. The adapter checks the file's own header for the
  columns it reads and would have refused the file without them. It did
  not refuse. The layout's meaning of each column is therefore the 2020
  one, assumed unchanged.
- **Pilot:** Delaware (FIPS 10), all legal forms together, at the total,
  two-digit and three-digit industry levels: 103 cells, 1,133 candidates.
  Size-class columns are not read.
- **Noise flags.** The layout says flag N means "Not available or not
  comparable. Employment or payroll field set to zero." The adapter drops
  that zero and keeps the flag. No Delaware cell at these levels carries N
  for employment; among the 20 manufacturing subsectors held, 11 are
  flagged G, 7 H and 2 J.
- **Small cells.** Primary metals in Delaware is 4 establishments. The
  figure is the Bureau's published one. It is still a count, never joined
  to a named site, and the caveats say it must not be used to identify one.
- The Bureau is named as the source in the console footer and API answers.

### USACE National Inventory of Dams (`usace-nid`): approved for summary counts only

- **Access:** a documented public API ("Base URL:
  nid.sec.usace.army.mil/api"; "Currently, you can develop your application
  with the public API") and a downloads page. No key mentioned.
- **Not found:** any statement on reuse; any rate limit. The "about" page
  did not load in the reader.
- **Why the field choice is yours, not mine.** The inventory is known to
  carry, per dam, a hazard potential classification, a condition
  assessment and emergency-plan status, with positions. Loading those would
  put facility-level weakness into the store, which this project's rules
  forbid. A dams module could only ever hold a plain inventory (type,
  purpose, owner category, year completed, state). Many dams are privately
  owned and named after a person, so the pilot would also have to leave
  private owners out, as Transportation leaves out private airstrips.
- **Decision needed from you:** whether a Dams inventory that narrow is
  worth having. If yes, I would read the field list and come back with the
  exact columns before anything is approved.
- **Decision, 2026-12-09:** "approve a narrow dams inventory and build
  Dams".
- **The field list, read 2026-12-09** (the API's own specification). A
  record about one dam has 90 fields. They include the hazard class,
  condition assessment, emergency-plan fields, a risk classification, risk
  notes, the position and owner names. The specification does not say that
  a request can leave fields out, so asking for one dam's record would
  bring all of that into the local copy. No such record is requested.
- **What is read instead.** The inventory's website fills its front page
  from a summary endpoint, `/api/context-summaries/`. Two requests: the
  nation and Delaware. From each summary five things are read: the number
  of dam systems, and that number by primary purpose, owner category, dam
  type and period completed. That is the inventory described above (type,
  purpose, owner category, year completed, state) as counts instead of
  rows, so no dam is named and the question of dams named after their
  private owners does not arise. The owner category "private" is a count.
- **What to weigh.** Each summary also carries counts by hazard class and
  emergency-plan status, an incident count and some percentages. They are
  state-wide and national figures, not about any one dam; they stay in the
  stored copy of the answer and are never read into a record. Still no
  statement on reuse was found.
- **Run, 2026-12-09:** two requests, 94 counts, 562 candidates, all
  unreviewed. The inventory lists 92,663 dam systems for the nation and 83
  for Delaware. For Delaware the source gives 80 under the type label
  "gravity" and 0 under "earth", while the nation is mostly "earth"; the
  labels are kept as given and not corrected.

### USDA FSIS (`usda-fsis`) and FCC (`fcc-uls`): could not be read

`www.fsis.usda.gov` and `www.fcc.gov` answered HTTP 403 to a browser, as
`www.bts.gov` and `www.sec.gov` did earlier. Nothing is known about their
terms from here. If you can read either page yourself and tell me what it
says about reuse and where the file is, I can write the packet from that.
FCC licence data also names licensees, many of them private persons, so
any pilot would need a licence class that only organizations hold.

## Fifth round (2026-12-09): the rank-3 sectors

Asked to review the sources for Defense Industrial Base, Emergency
Services, Government Facilities and Nuclear. **Nothing here is a
decision**, and none of these is changed in `sources.yaml`. Pages were read
with a browser; no data endpoint was called.

| Source | Sector | Could be read? | Reuse stated? | Key | Ready for a decision? |
|---|---|---|---|---|---|
| OpenFEMA disaster declarations | Emergency Services | yes | conditions stated | none | yes |
| NRC datasets and reactor list | Nuclear | yes | yes, no restrictions | none | approved; adapter built and run 2026-12-09 |
| USAspending | Defense Industrial Base | yes | yes; the D&B limit read 2026-12-09 covers recipient data, which is not read | none mentioned | approved for totals only; adapter built and run 2026-12-09 |
| GSA owned and leased properties | Government Facilities | catalogue entry and GSA's own app | yes (CC0, on the catalogue entry) | none | approved for counts by state only; adapter built and run 2026-12-09 |
| SAM.gov entity data | Defense Industrial Base | yes | not found | personal account key | no; not recommended |

### OpenFEMA (`fema`): ready for a decision

- **Dataset:** "Disaster Declarations Summaries - v2", 70,702 records,
  offered whole as CSV or JSON (10 to 50 MB)
  (https://www.fema.gov/openfema-data-page/disaster-declarations-summaries-v2).
  A row is a declaration for an area: type, incident type, dates, state,
  county. No person appears.
- **Key:** "Use of the API is free, requires no registration".
- **Limits:** "200 requests/5-minute window per IP address"; "No more than
  2 concurrent requests per IP address". Over the limit: "HTTP 429 ...
  Repeated violations may result in an IP being blocked."
- **Terms** (https://www.fema.gov/about/openfema/terms-conditions):
  - "you agree that the data will be used solely for statistical research
    or as a reporting record."
  - "you agree not to reidentify nor attempt to reidentify the individuals
    whose data is aggregated."
  - "the data cannot be used to make determinations that might affect an
    individual's rights or eligibility for benefits."
  - "You agree you will cease using the data and destroy any copy you may
    have if requested by FEMA."
  - Users "must clearly state" this notice: "This product uses the Federal
    Emergency Management Agency's OpenFEMA API, but is not endorsed by FEMA.
    The Federal Government or FEMA cannot vouch for the data or analyses
    derived from these data after the data have been retrieved from the
    Agency's website(s)."
  - Cite the endpoint and the date and time retrieved.
- **FEMA recommends** a client name with "a custom application name and
  contact email". The collector sends its name; whether to add a contact
  address is the owner's decision, as it was for the SEC.
- **Who would own it.** Four profiles list FEMA. A source has one owner, so
  Emergency Services would bind it and the other three could not use it
  until an engine is given it instead.
- **If you approve:** host `www.fema.gov`, this one dataset, research use;
  the notice shown wherever notices are.

**Approved by the owner 2026-12-09 and run live once:**

- One request for Delaware's rows with the count: 55 rows, the number the
  response counted. No key. The collector sent its own name, without a
  contact address.
- The source has one row per declaration and designated area. They are
  grouped into 26 declarations, each with its areas, and loaded as 422
  candidates. Had two rows of one declaration disagreed, the copy would
  have been refused; none did.
- By FEMA's declaration type: 20 major disaster (DR), 6 emergency (EM). By
  FEMA's incident type: Hurricane 10, Snowstorm 5, Severe Storm 4,
  Biological 2, Flood 2, and one each of Coastal Storm, Drought and Winter
  Storm. The earliest fiscal year is 1962.
- `false` on a program flag is FEMA's answer and is kept. A blank end date
  stays absent.
- FEMA's notice is shown in the console footer and in API answers.
- While writing the adapter I asked the endpoint for two rows and the
  count. Nothing from that was kept.
- The catalog had one `fema` source for both OpenFEMA and the National
  Risk Index. The approval is for OpenFEMA, so the index became its own
  source, `fema-nri`, unreviewed. The catalog now has 58 sources.

### NRC (`nrc-adams`): ready for a decision; file link to confirm

- **What was read:** the NRC Datasets page lists "Commercial Nuclear Power
  Reactors – Operating Reactors", research and test reactors, dry cask
  storage licensees and others, most "Last Updated 02/23/2023"
  (https://www.nrc.gov/documents-reports/document-collections/nrc-datasets).
  A separate page gives the current "List of Power Reactor Units. Table of
  plant name, docket and license number, reactor type, location, operator
  and NRC region".
- **Reuse** (https://www.nrc.gov/about-nrc/site-disclaimer): "NRC's website
  constitutes a U.S. Government Work ... there are no restrictions on use
  ... NRC would appreciate the courtesy of credit for the publication."
- **Not found:** a key requirement; rate limits; the file addresses behind
  the dataset titles. The ADAMS document system could not be reached and is
  not what a pilot needs.
- **What a pilot would hold:** the licensed power reactor units as the NRC
  lists them: name, docket, licence number, reactor type, state, operator,
  region. Operators are companies. Nothing else: no positions, no emergency
  zones, no inspection findings, no spent-fuel detail.
- **If you approve:** host `www.nrc.gov`, research use; I confirm the file
  link before writing the adapter, as I did for ECHO.
- **Run, 2026-12-09:** the link confirmed is the NRC's own page "List of
  Power Reactor Units" on `www.nrc.gov`, not the 2023 spreadsheet: the page
  is current and needs no spreadsheet reader. One request, 95 units, 570
  candidates, all unreviewed. The whole list was read because Delaware has
  no unit and a one-state pilot would be empty.
- **A correction made before anything was committed:** the page gives each
  location as a distance from a named town ("18 miles SE of Wilmington,
  DE"). The state in that text is the town's, not necessarily the unit's:
  two plants in New Jersey are measured from Wilmington. The field is
  therefore named `reference_town_state_as_reported`, and its count says so.
  The page does not give the unit's own state. The distance and town are
  not kept.

### USAspending (`usaspending`): ready for a decision, for totals only

- **Reuse** (https://www.usaspending.gov/about): "The data on this site is
  available to copy, adapt, redistribute, or otherwise use for
  non-commercial or for commercial purposes, subject to the Limitation on
  Permissible Use of Dun & Bradstreet, Inc. Data noted on the homepage."
  I did not find the text of that limitation on the pages read.
- **Key and limits:** the API tutorial mentions no key. No rate limit found.
- **Why totals only.** Award records name recipients, and the API's own
  example filters on recipient type "Individual". A list of defense
  contractors with amounts is also the kind of named ranking this project
  does not produce. A pilot would ask only for sums by category (for
  example Department of Defense contract obligations by industry code for
  one state and year) and never for a recipient.
- **Who would own it.** Two profiles list it, so it would go to the
  economic engine, and Defense Industrial Base would consume it, as
  Critical Manufacturing consumes Census.
- **If you approve:** host `api.usaspending.gov`, category totals only,
  research use; I confirm the one endpoint and its fields first.
- **The Dun & Bradstreet limitation, read 2026-12-09**
  (https://www.usaspending.gov/db_info). It covers "each entity's DUNS
  Number and its associated business information": business name, address
  and the like. It asks for attribution to D&B when that data is used,
  forbids using it "in bulk", and says: "Systematic access (electronic
  harvesting) or extraction of content from the website, including the use
  of 'bots' or 'spiders', is prohibited." The totals read here hold no D&B
  data, and they come from the documented public API in three requests. The
  owner may still want to weigh that sentence; it is quoted here so the
  decision is theirs.
- **Endpoints confirmed, 2026-12-09.** The example in this review (totals
  by industry code) is served only by endpoints that take a request body
  (`POST /api/v2/search/spending_by_category/naics/`). The collector sends
  none, and changing shared fetch code was not asked for. Three endpoints
  that need no body give totals for one agency and fiscal year:
  `/api/v2/agency/097/awards/`, `.../obligations_by_award_category/` and
  `.../sub_agency/`, where 097 is the Department of Defense. One small
  request to each confirmed the fields.
- **Run, 2026-12-09:** three requests, fiscal year 2025 (the latest that
  had ended), 33 totals, 273 candidates, all unreviewed: 1 for the agency,
  6 award categories, 26 sub-agencies. The contracting offices listed under
  each sub-agency are dropped. One sub-agency's total is negative; it is
  kept as given.
- **Industry totals, 2026-12-09.** The owner allowed the collector to send
  a request body ("allow the collector to send a request body and add
  industry totals"). The collector now can, for asking a question only:
  every gate applies as before, a body is at most 4,096 bytes, is never
  sent with a key, is stored beside the answer, and a redirect of such a
  request is not followed. A second target asks
  `search/spending_by_category/naics/` for contracts (award types A to D)
  awarded by the Department of Defense with actions dated 2024-10-01 to
  2025-09-30, for the whole country. The body carries those three filters
  and nothing else: no recipient, place or keyword.
- **Run, 2026-12-09:** fifteen page requests (ten carried rows and five were
  empty: the response gives no count, so a fixed number is asked and the
  copy is refused unless the last page says there are no more). 931 rows:
  927 industry codes, loaded as 6,489 candidates, all unreviewed; and 4
  amounts the source gives with no code and no title, which are not loaded
  because nothing identifies them. They remain in the stored copy. National
  only: in a small state one industry cell can be one company.

### GSA Inventory of Owned and Leased Properties (`gsa-buildings`): approved for counts only

- **What was read:** the data.gov entry: two spreadsheets (buildings,
  leases) updated 2026-12-04, licence
  `https://creativecommons.org/publicdomain/zero/1.0/`, access level
  "public". GSA's own page for it returned "not found", so the download
  host is unconfirmed.
- **Why the choice is yours.** The files list federal buildings with
  addresses and positions. A store of those is a list of real sites. The
  profile already says "Protect sensitive facility details." The only form
  I would propose is counts by state of owned and leased buildings, with no
  building named and no address kept.
- **Also:** the files are spreadsheets, which the project cannot read
  today without a new dependency or its own reader.
- **Decision needed from you:** whether counts by state are worth having.
- **Decision, 2026-12-09:** "approve GSA counts by state and build
  Government Facilities".
- **Where the data is read, confirmed 2026-12-09.** The catalogue's
  spreadsheets download from `inventory.data.gov`, which redirects to a
  shared Amazon storage host, under an address that carries the week's
  date. Reading them would put every address and position in the local
  copy and would need a spreadsheet reader. They are not used. GSA's own
  web app (https://www.iolp.gsa.gov/iolp/) reads a public data service,
  described there as "IOLP Data Service for production viewer. This
  service is updated weekly". That service can count for itself, so the
  adapter asks it for two things only: the number of assets, and that
  number grouped by state, owned-or-leased indicator and asset type. No
  row about a single asset is requested or received.
- **What to weigh.** The service is on `services1.arcgis.com`, Esri's
  shared host, as the BTS data is. The CC0 licence is stated on the
  catalogue entry; the service states no licence of its own. The layer
  also carries contact names and emails; they are never asked for.
- **Run, 2026-12-09:** two requests. The service counts 14,827 assets in
  109 groups across 56 states and territories; every group's asset type is
  "BUILDING". 545 candidates, all unreviewed. An answer that carries
  anything beyond the three grouping values and a count, or whose groups
  do not add up to the service's own total, is refused.

### SAM.gov (`sam-gov`): not recommended

The entity API needs a key from a personal SAM.gov account, retrieved with
a one-time password sent to that account's email, and serves three tiers
("Public", "FOUO (CUI)", "Sensitive (CUI)"). No reuse statement was found.
Entity records name registrants, some of them individuals. USAspending
totals serve the same sector without any of this.

## Sixth round (2026-12-09): other sources for Food and Agriculture and Communications

Asked to find different sources, because the FSIS and FCC sites refuse
automated reading. **Nothing here is a decision**, and nothing is changed
in `sources.yaml`. Pages were read with a browser; for two catalogues the
dataset's own description was read. No data row was requested.

| Source | Sector | Could be read? | Reuse stated? | Key | Ready? |
|---|---|---|---|---|---|
| Census County Business Patterns (already held) | both | already approved | yes (approved 2026-12-09) | none | yes: no new decision needed |
| openFDA food recalls (already held) | Food and Agriculture | already approved | yes | none | needs a design decision, not a rights decision |
| USDA NASS Quick Stats | Food and Agriculture | yes | yes, public domain | a key, by email registration | yes, if the owner registers a key |
| FCC open data portal: fixed broadband coverage by area | Communications | yes | yes, public domain | none seen | yes, with one caution |
| USAC open data | Communications | yes | yes | none seen | only as totals; not recommended first |
| Census American Community Survey | Communications | yes | terms read | a key | marginal |
| FDA data dashboard | Food and Agriculture | yes | not found | credentials | no; not recommended |
| USDA Economic Research Service | Food and Agriculture | yes | not found on the page read | n/a | no |
| FCC National Broadband Map | Communications | no (HTTP 403) | n/a | n/a | no |

### Census County Business Patterns, through the economic engine: ready now

The economic engine already holds the Delaware 2023 copy. It has cells for
industries both sectors could ask about, exactly as Critical Manufacturing
and Commercial Facilities do:

- **Food and Agriculture:** food manufacturing (NAICS 311), beverage and
  tobacco product manufacturing (312), grocery and related wholesalers
  (424, which is broader), food and beverage stores (445), food services
  and drinking places (722), support activities for agriculture (115), and
  the sector total for agriculture, forestry, fishing and hunting (11).
  **The held copy has no cell for crop production (111) or animal
  production (112)**, so this says nothing about farms.
- **Communications:** telecommunications (517), broadcasting (515), data
  processing and hosting (518), other information services (519), and the
  information sector total (51). No cell for 516 is held.

No new source, no new fetch and no new approval. Each module would bind
nothing, consume `census-cbp`, and say that its reading of the sector as
those industries is its own. It would describe industries in one state and
never a business. It needs `census-cbp` added to each sector's profile.

### openFDA food recalls (`openfda`): moved to a shared recall engine 2026-12-09

The approved openFDA adapter reads recall enforcement reports for drugs,
devices and food, and 100 food records are held as a sample. The
Healthcare module owns the source, and a sector may consume only an
engine's source, never another sector's. Letting Food and Agriculture ask
about food recalls means moving `openfda` from the Healthcare module to a
shared engine. That changes who owns a source, so it is the owner's call.
The source's own caution stays: recall data should not drive public
alerts.

### USDA NASS Quick Stats (`usda-nass`): ready if a key is registered

- **What it is** (https://quickstats.nass.usda.gov/api): "official
  published aggregate estimates related to U.S. agricultural production",
  from sample surveys and the Census of Agriculture, with "state- and
  county-level aggregates". This is the farm side that County Business
  Patterns lacks. An estimate names no farm.
- **Reuse** (https://www.nass.usda.gov/data-and-statistics/citation-request):
  "Most of the information available from this site is within the public
  domain. Public domain information on the National Agricultural
  Statistics Service (NASS) Web pages may be freely downloaded and
  reproduced. However, it is requested that in any subsequent use of this
  work, USDA-NASS be given appropriate acknowledgment."
- **Key:** "you must first agree to the NASS Terms of Service and obtain
  an API key. In registering for the key, you must provide a valid email
  address." I have not read the Terms of Service text itself. Registering
  is something only the owner can do; the key would go into the
  environment's secrets, never into a file.
- **A pilot would hold:** a handful of state-level estimates for one
  state and year (for example farms, land in farms, and sales by
  commodity group), as published, with the source's own suppression codes
  kept as given.

### FCC open data portal (`fcc-opendata`, `opendata.fcc.gov`): approved for national and state rows of one table

- **Readable.** Unlike `www.fcc.gov`, the portal answered. It is a
  catalogue of about 100 datasets.
- **The dataset:** "Area Table June 2021 Status V1" (id `xvwq-qtaj`):
  "Summary data of fixed broadband coverage by geographic area". Columns:
  type of area (national, state, county and others), area id, technology,
  urban or rural, tribal or not, speed, and the population with zero, one,
  two, or three or more providers. No provider is named.
- **Reuse:** the catalogue gives the licence as "Public Domain U.S.
  Government". A sister dataset says: "Broadband data from FCC Form 477,
  and data from the U.S. Census Bureau that are presented on this site are
  offered free and not subject to copyright restriction ... While not
  required, when using content, data, documentation, code and related
  materials from fcc.gov or broadbandmap.fcc.gov in your own work, we ask
  that proper credit be given."
- **It is old.** The dataset's own note: "The data collected to create
  this dataset was in place through data as of June, 2021. For more recent
  broadband availability data, please see https://broadbandmap.fcc.gov".
  That newer site refused reading (HTTP 403). Anything built on this would
  be labelled as June 2021 figures.
- **The caution.** A count of people with one provider or none, for a
  small area, starts to describe where service depends on a single
  company. I would read national and state rows only, never county or
  place.
- **Not from the same portal:** the consumer complaint datasets are
  individual complaints from people and would not be read. Licence
  (ULS) extracts on the portal name licensees.

### USAC open data (`opendata.usac.org`): possible later, totals only

"Anyone is free to use, re-use, and redistribute the data in our
datasets." The datasets are the universal service programs (E-Rate, Rural
Health Care, Lifeline, High Cost) and their rows name schools, libraries,
clinics and providers. Only totals by state and program could be held, as
with USAspending. It describes subsidy programs more than the sector, so I
would not start here.

### Census American Community Survey (`api.census.gov`): marginal

Household internet subscription estimates by state. The API's terms were
read; they match the County Business Patterns terms already recorded (no
identifying anyone; the Bureau's notice shown). "All data queries to the
Census Data API now require an API key." It describes households that use
the sector's services, not the sector.

### Not recommended

- **FDA data dashboard:** needs an account ("Authorization-User",
  "Authorization-Key"); inspection and compliance records name firms. No
  reuse statement found.
- **USDA Economic Research Service:** the policies page read says nothing
  about reuse.
- **FCC National Broadband Map:** HTTP 403 to a browser.

### What I would do, in order

1. Build both sectors on County Business Patterns now. Nothing new to
   approve. **Done 2026-12-09** (`docs/sectors/food-ag.md`,
   `docs/sectors/comms.md`). Data processing (518) and other information
   services (519) were left out of Communications: they are nearer the
   Information Technology sector. Warehousing (493) was added to Food and
   Agriculture for cold storage, stated to be mostly not food.
2. If the owner wants more for Communications: approve the FCC portal's
   2021 coverage table, national and state rows only. **Approved and
   built 2026-12-09.** Two technology groupings are read (all six
   together, and all but satellite): 2,478 rows. The other 61 groupings
   and every smaller area are never asked for.
3. If the owner wants the farm side: register a NASS key.
4. Decide separately whether `openfda` should move to a shared engine.
   **Decided and done 2026-12-09:** the `recalls` engine owns it;
   Healthcare and Food and Agriculture consume it.

## Decisions

| Date | Source | Decision | By |
| --- | --- | --- | --- |
| 2026-12-07 | CISA KEV (`cisa-kev`) | approved: verified, rights approved | project owner |
| 2026-12-07 | openFDA (`openfda`) | approved: verified, rights approved | project owner |
| 2026-12-07 | EIA Open Data (`eia`) | approved: verified, rights approved | project owner |
| 2026-12-07 | EPA FRS (`epa-frs`) | approved for research use only: verified, rights approved with a use limit | project owner |
| 2026-12-07 | EPA TRI (`epa-tri`) | rights approved for research use only; **not verified** (no confirmed endpoint) | project owner |
| 2026-12-07 | EPA ECHO (`epa-echo`) | rights approved for research use only; **not verified** (endpoint host unconfirmed) | project owner |
| 2026-12-08 | EPA ECHO (`epa-echo`) | endpoint confirmed (the weekly bulk files on `echo.epa.gov`): verified; the research-use limit stays | project owner |
| 2026-12-08 | NVD (`nvd`) | approved: verified, rights approved; NVD's notice is displayed | project owner |
| 2026-12-08 | EPA SDWIS (`epa-sdwis`) | approved for research use only: verified on host `echo.epa.gov` (the SDWIS bulk file), its own source bound by the Water module ("approve SDWIS and build the Water module") | project owner |
| 2026-12-09 | OpenFEMA (`fema`) | approved for research use only: Disaster Declarations Summaries, verified on host `www.fema.gov` ("approve OpenFEMA, NRC and USAspending totals"). The National Risk Index is a different product and is now its own unreviewed source, `fema-nri` | project owner |
| 2026-12-09 | NRC (`nrc-adams`) | approved for research use only: the reactor list and datasets on `www.nrc.gov`. Adapter built and run the same day for the list of power reactor units only | project owner |
| 2026-12-09 | USAspending (`usaspending`) | approved for research use only, category totals only, never a named recipient: host `api.usaspending.gov`. Adapter built and run the same day: Department of Defense totals for one fiscal year, no award and no recipient | project owner |
| 2026-12-09 | GSA inventory (`gsa-buildings`) | approved for research use only, counts by state only, never a building, address or position ("approve GSA counts by state"): host `services1.arcgis.com`, the service GSA's own app reads. Adapter built and run the same day | project owner |
| 2026-12-09 | National Inventory of Dams (`usace-nid`) | approved for research use only, a narrow inventory ("approve a narrow dams inventory"): host `nid.sec.usace.army.mil`, the summary endpoint only; never a single dam, position, hazard class, condition or emergency-plan status. No reuse statement was found on the source. Adapter built and run the same day | project owner |
| 2026-12-09 | Census County Business Patterns (`census-cbp`) | approved for research use only, bulk file only: verified on host `www2.census.gov` ("approve Census CBP for research use") | project owner |
| 2026-12-09 | BTS NTAD (`bts`) | a military airfield FAA lists as public-use stays in the pilot as FAA lists it ("keep Dover as FAA lists it") | project owner |
| 2026-12-09 | FCC open data portal (`fcc-opendata`) | approved for research use only ("approve the FCC 2021 coverage table"): host `opendata.fcc.gov`, one table (`xvwq-qtaj`, June 2021), national and state rows only; no county, place, district or tribal-area row, and no complaint or licence dataset | project owner |
| 2026-12-09 | openFDA (`openfda`) | ownership moved from the Healthcare module to a shared `recalls` engine so Food and Agriculture can read food recall reports ("move openFDA to a shared engine and add food recalls"); rights, fields and limits unchanged | project owner |
| 2026-12-08 | BTS NTAD (`bts`) | approved for research use only: verified on host `services.arcgis.com` ("approve BTS for research use") | project owner |
| 2026-12-08 | FDIC BankFind (`fdic-bankfind`) | approved for research use only (no reuse statement was found): verified on host `api.fdic.gov` ("approve FDIC and CMS for research use") | project owner |
| 2026-12-08 | CMS Provider Data (`cms-provider-data`) | approved for research use only (no reuse statement was found): verified on host `data.cms.gov`; no adapter yet, so nothing is fetched | project owner |
| 2026-12-08 | CMS Provider Data (`cms-provider-data`) | requests to CMS name both the library and the collector ("name both the library and the tool"), after the site refused the collector's plain name | project owner |
| 2026-12-07 | EPA RMP (`epa-rmp`) | rights approved for research use only; **not verified** (public access to some fields is limited, no endpoint) | project owner |

The owner approved these three on the packets above ("approve CISA KEV,
openFDA and EIA"). The cautions in each packet still hold: no CISA logo or
implied endorsement; openFDA recall data is not to drive public alerts and
some fields (GMDN) are not public domain; EIA asks for attribution with a
date.

Adapters (2026-12-07):

- openFDA enforcement: run live once without a key, three requests, the 100
  most recently reported recalls each for drug, device and food (source
  totals 18,202, 40,665 and 29,652; last updated 2026-11-25). It is a sample.
  The nested `openfda` object is dropped, which keeps GMDN terms out. A key
  in `CII_OPENFDA_KEY` is used if present.
- EIA: written but not run, because every call needs a key
  (`CII_EIA_KEY`, sent in the `X-Api-Key` header). The route
  `electricity/facility-fuel` and its field names are unconfirmed until the
  first live run.
- A key is never written to a record, a report or an error message.
- Refresh: once a target's responses are all held, the next `cii collect`
  reads the source again as a new run and reports whether the content
  changed. Earlier responses are kept. A held copy younger than an hour is
  not asked for again (`--min-age-minutes`, 0 to always ask); that limit is
  ours, not the source's. An unfinished run is resumed, not restarted.

EPA decision (2026-12-07): the owner approved all four chemical-sector EPA
sources and chose "research use only for now". Each carries the use limit
"non-commercial research and internal use only; commercial use needs
confirmation from EPA or counsel", because EPA's general disclaimer speaks
of non-commercial use and no data licence was found on the API pages.

Approval of rights is not verification of an endpoint. Only FRS has a
confirmed download, so only FRS is fetched. TRI,
ECHO and RMP stay unfetchable until their endpoint, and for RMP what the
public may access, is confirmed from EPA's own documentation.

FRS adapter (2026-12-07, version 2): reads EPA's bulk file and **has run
live once**.

- The first version called the FRS web service. Its documented host
  `ofmpub.epa.gov` redirects to `frs-public.epa.gov`, which closed every
  connection from the cloud machine. EPA's own state-file host
  (`ordsext.epa.gov`) answered 502. The owner approved switching to a bulk
  download; the web-service hosts were taken off the allowlist.
- The file is "FRS Facilities and Linkages",
  `https://echo.epa.gov/files/echodownloads/frs_downloads.zip`, described at
  https://echo.epa.gov/tools/data-downloads/frs-download-summary. EPA says
  of it: "this is not a complete FRS download"; it holds facilities with a
  valid FRS ID that are cross-referenced to a program system ECHO covers.
- First run: one request, 375,840,132 bytes, stored whole under its hash.
  Members and columns matched EPA's data dictionary. Our own limit: the
  file is not asked for again within six days unless told to.
- Records are a pilot: Delaware facilities that the TRI system (TRIS) links
  to: 196 on the first run, one without coordinates. The file names no
  datum for coordinates and gives no date per record, so neither is claimed.
- Facilities load as identity only: location, address facts and the
  program identifiers they are listed under (2,255 candidate assertions).
  No link between an FRS record and a program record is asserted; that is
  a person's judgement.
- Version 3 also reads the NAICS and SIC files: 647 NAICS and 391 SIC
  listings on the 196 pilot facilities. Codes are listed per program
  record, so a facility can carry several; each is kept with the program
  system that lists it and none is chosen as "the" code. In those two
  files EPA's data dictionary names a column `PGM_SYS_ACRNM`, but the file
  fetched on 2026-12-07 spells it `PGM_SYS_ACNRM`; either is read.
- A new adapter version does not fetch the file again: bytes fetched for
  the same target within the refresh wait are reused, and the manifest
  records which job they came from.
- Reading the archive takes about half a minute, so the records made from
  it are kept in a rebuildable cache beside the raw store (`derived/`). The
  cache is not evidence; assertions cite the raw artifact.

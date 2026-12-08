"""EPA SDWIS: the public water system inventory, from the bulk file on EPA's ECHO site.

Read from ``SDWA_latest_downloads.zip`` (https://echo.epa.gov/tools/data-downloads,
"SDWIS Dataset"), with columns as EPA's SDWIS Data Download Summary documents
them. One request fetches the national ZIP (several hundred megabytes), kept
whole and hashed. The records made from it are a small pilot: the public
water systems whose primacy agency is one state, in the latest quarterly
snapshot the file holds.

Only the inventory table is read, and only the columns named below. The file
also carries each system's administrative contact (a person's name, email
and telephone numbers), addresses, site visits, violations and which system
sells water to which. None of that is read here.

What a row says is what a primacy agency reported to EPA for that quarter.
Values are copied as given: a population or a count stays the source's text,
and a blank stays absent.

Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile

URL = "https://echo.epa.gov/files/echodownloads/SDWA_latest_downloads.zip"
MEMBER = "SDWA_PUB_WATER_SYSTEMS.csv"
PILOT_PRIMACY_AGENCY = "DE"
KEYS = ("SUBMISSIONYEARQUARTER", "PWSID")
COLUMNS = ("PWS_NAME", "PRIMACY_AGENCY_CODE", "EPA_REGION", "PWS_ACTIVITY_CODE", "PWS_TYPE_CODE", "OWNER_TYPE_CODE",
           "POPULATION_SERVED_COUNT", "PRIMARY_SOURCE_CODE", "GW_SW_CODE", "SERVICE_CONNECTIONS_COUNT",
           "IS_WHOLESALER_IND", "IS_SCHOOL_OR_DAYCARE_IND", "PRIMACY_TYPE")
# Present in the file and never read: a person's name and how to reach them.
NEVER_READ = ("ADMIN_NAME", "EMAIL_ADDR", "PHONE_NUMBER", "PHONE_EXT_NUMBER", "FAX_NUMBER", "ALT_PHONE_NUMBER",
              "ADDRESS_LINE1", "ADDRESS_LINE2", "ORG_NAME")
MAX_SYSTEMS = 5000
MAX_MEMBER_BYTES = 8_000_000_000
_PWSID = re.compile(r"^[A-Z0-9]{2}[A-Z0-9]{7}$")
_QUARTER = re.compile(r"^\d{4}Q[1-4]$")


class EpaSdwisAdapter:
    source_id, name, version = "epa-sdwis", "epa_sdwis_water_systems", "1"
    max_bytes = 1_200_000_000
    cache_normalized = True
    min_refresh_seconds = 30 * 24 * 3600   # EPA refreshes it quarterly

    def requests(self, target) -> list[str]:
        if target.locator != "water-systems":
            raise ValueError(f"epa-sdwis has no target {target.locator!r}")
        return [URL]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        try:
            archive = zipfile.ZipFile(io.BytesIO(body))
        except zipfile.BadZipFile as e:
            raise ValueError(f"SDWIS: not a ZIP archive ({e})") from e
        with archive:
            names = {i.filename.rsplit("/", 1)[-1].upper(): i for i in archive.infolist()}
            info = names.get(MEMBER.upper())
            if info is None:
                raise ValueError(f"SDWIS: the archive has no {MEMBER}")
            if info.file_size > MAX_MEMBER_BYTES:
                raise ValueError(f"SDWIS: {MEMBER} claims an implausible size; refused")
            by_quarter: dict[str, dict[str, dict]] = {}
            with archive.open(info) as raw:
                reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
                missing = [c for c in (*KEYS, *COLUMNS) if c not in (reader.fieldnames or ())]
                if missing:
                    raise ValueError(f"SDWIS: {MEMBER} lacks the column(s) {', '.join(missing)}")
                for n, row in enumerate(reader):
                    if (row.get("PRIMACY_AGENCY_CODE") or "").strip().upper() != PILOT_PRIMACY_AGENCY:
                        continue
                    quarter, pwsid = (row.get("SUBMISSIONYEARQUARTER") or "").strip(), (row.get("PWSID") or "").strip()
                    if not _QUARTER.match(quarter) or not _PWSID.match(pwsid):
                        raise ValueError(f"SDWIS row {n} lacks a valid SUBMISSIONYEARQUARTER or PWSID")
                    systems = by_quarter.setdefault(quarter, {})
                    if pwsid in systems:
                        raise ValueError(f"SDWIS row {n} repeats {pwsid} in {quarter}")
                    # Built column by column: a column not named above cannot reach a record.
                    systems[pwsid] = {"PWSID": pwsid, "SUBMISSIONYEARQUARTER": quarter,
                                      **{c: v for c in COLUMNS if (v := (row.get(c) or "").strip())}}
        if not by_quarter:
            return []
        latest = by_quarter[max(by_quarter)]              # the newest snapshot only; older quarters are not merged in
        if len(latest) > MAX_SYSTEMS:
            raise ValueError(f"SDWIS: more than {MAX_SYSTEMS} systems in the pilot scope; narrow it")
        return [dict(latest[p], record_index=n) for n, p in enumerate(sorted(latest))]

"""EPA Facility Registry Service: facility identities, from EPA's bulk file.

Read from the "FRS Facilities and Linkages" file that EPA's ECHO site
publishes (https://echo.epa.gov/tools/data-downloads/frs-download-summary).
EPA says of it: "this is not a complete FRS download"; it holds facilities
with a valid FRS ID that are cross-referenced to one of the program systems
ECHO covers. The FRS web service this adapter first used never answered
from the build machine, so the owner approved switching to the bulk file.

One request fetches the national ZIP (several hundred megabytes). It is kept
whole and hashed, so what EPA served can be replayed; the records made from
it are a deliberately small pilot: facilities in one state that the Toxics
Release Inventory system (TRIS) links to. A sample for building and review,
not the registry.

The file gives coordinates without naming a datum, and no date per record.
Industry codes (NAICS, SIC) are listed per program record, so one facility
can carry several; each is kept with the program system that lists it.

Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile

URL = "https://echo.epa.gov/files/echodownloads/frs_downloads.zip"
PILOT_STATE, PILOT_PROGRAM = "DE", "TRIS"
FACILITIES, LINKS = "FRS_FACILITIES.csv", "FRS_PROGRAM_LINKS.csv"
PROGRAM_COLUMNS = ("PGM_SYS_ACRNM", "PGM_SYS_ACNRM")
CODE_FILES = (("naics", "FRS_NAICS_CODES.csv", "NAICS_CODE"), ("sic", "FRS_SIC_CODES.csv", "SIC_CODE"))
FACILITY_COLUMNS = {"REGISTRY_ID": "RegistryId", "FAC_NAME": "FacilityName", "FAC_STREET": "LocationAddress",
                    "FAC_CITY": "CityName", "FAC_COUNTY": "CountyName", "FAC_STATE": "StateAbbr",
                    "FAC_ZIP": "ZipCode", "LATITUDE_MEASURE": "Latitude", "LONGITUDE_MEASURE": "Longitude"}
LINK_COLUMNS = {"PGM_SYS_ACRNM": "ProgramSystemAcronym", "PGM_SYS_ID": "ProgramSystemId",
                "PRIMARY_NAME": "ProgramFacilityName"}
MAX_FACILITIES = 5000
MAX_MEMBER_BYTES = 8_000_000_000          # refuse a member that claims to unpack to more than this
_REGISTRY_ID = re.compile(r"^\d{6,15}$")


def _rows(archive: zipfile.ZipFile, member: str, needed):
    names = {i.filename.rsplit("/", 1)[-1]: i for i in archive.infolist()}
    info = names.get(member)
    if info is None:
        raise ValueError(f"FRS: the archive has no {member}")
    if info.file_size > MAX_MEMBER_BYTES:
        raise ValueError(f"FRS: {member} claims to unpack to {info.file_size} bytes; refused")
    with archive.open(info) as raw:
        reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
        missing = [c for c in needed if c not in (reader.fieldnames or ())]
        if missing:
            raise ValueError(f"FRS: {member} lacks the column(s) {', '.join(missing)}")
        yield from reader


def _clean(value) -> str | None:
    s = (value or "").strip()
    return s or None


class EpaFrsAdapter:
    source_id, name, version = "epa-frs", "epa_frs_facilities", "3"
    max_bytes = 600_000_000                # one national file; the collector's usual cap is far smaller
    cache_normalized = True                # reading the archive takes about half a minute
    min_refresh_seconds = 6 * 24 * 3600    # EPA refreshes it about weekly; do not pull it more often

    def requests(self, target) -> list[str]:
        if target.locator != "facility-registry":
            raise ValueError(f"epa-frs has no target {target.locator!r}")
        return [URL]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        return self._read(body)

    @staticmethod
    def _read(body: bytes) -> list[dict]:
        try:
            archive = zipfile.ZipFile(io.BytesIO(body))
        except zipfile.BadZipFile as e:
            raise ValueError(f"FRS: not a ZIP archive ({e})") from e
        with archive:
            found: dict[str, dict] = {}
            for n, row in enumerate(_rows(archive, FACILITIES, FACILITY_COLUMNS)):
                if (row.get("FAC_STATE") or "").strip().upper() != PILOT_STATE:
                    continue
                rid, name = _clean(row.get("REGISTRY_ID")), _clean(row.get("FAC_NAME"))
                if not rid or not _REGISTRY_ID.match(rid) or not name:
                    raise ValueError(f"FRS facility row {n} lacks a valid REGISTRY_ID or a FAC_NAME")
                if rid in found:
                    raise ValueError(f"FRS facility row {n} repeats REGISTRY_ID {rid}")
                rec = {out: v for col, out in FACILITY_COLUMNS.items() if (v := _clean(row.get(col))) is not None}
                rec["programs"], rec["naics"], rec["sic"] = [], [], []
                found[rid] = rec
            seen = set()
            for row in _rows(archive, LINKS, ("REGISTRY_ID", *LINK_COLUMNS)):
                rec = found.get((row.get("REGISTRY_ID") or "").strip())
                if rec is None:
                    continue
                link = {out: v for col, out in LINK_COLUMNS.items() if (v := _clean(row.get(col))) is not None}
                key = (rec["RegistryId"], link.get("ProgramSystemAcronym"), link.get("ProgramSystemId"))
                if None in key or key in seen:
                    continue                      # a link without both identifiers, or one already read
                seen.add(key)
                rec["programs"].append(link)
            # Industry codes are listed per program record: the same facility can carry different
            # codes in different systems, so each is kept with the program that lists it.
            for field, member, column in CODE_FILES:
                seen = set()
                for row in _rows(archive, member, ("REGISTRY_ID", "PGM_SYS_ID", column)):
                    rec = found.get((row.get("REGISTRY_ID") or "").strip())
                    # EPA's data dictionary says PGM_SYS_ACRNM; the file fetched on 2026-12-07 spells it
                    # PGM_SYS_ACNRM. Either is read; a file with neither is refused.
                    acronym = next((c for c in PROGRAM_COLUMNS if c in row), None)
                    if acronym is None:
                        raise ValueError(f"FRS: {member} lacks a program acronym column")
                    code, program, pid = (_clean(row.get(c)) for c in (column, acronym, "PGM_SYS_ID"))
                    if rec is None or not code or not program or not pid:
                        continue
                    key = (rec["RegistryId"], code, program, pid)
                    if key not in seen:
                        seen.add(key)
                        rec[field].append({"code": code, "program": program, "id": pid})
        out = []
        for rid in sorted(found):
            rec = found[rid]
            if not any(p["ProgramSystemAcronym"] == PILOT_PROGRAM for p in rec["programs"]):
                continue
            rec["programs"].sort(key=lambda p: (p["ProgramSystemAcronym"], p["ProgramSystemId"]))
            for field, _, _ in CODE_FILES:
                rec[field].sort(key=lambda c: (c["code"], c["program"], c["id"]))
            rec["record_index"] = len(out)
            out.append(rec)
        if len(out) > MAX_FACILITIES:
            raise ValueError(f"FRS: more than {MAX_FACILITIES} facilities in the pilot scope; narrow it")
        return out

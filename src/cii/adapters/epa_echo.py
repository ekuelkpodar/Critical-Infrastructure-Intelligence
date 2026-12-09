"""EPA ECHO Exporter: EPA's one-line-per-facility compliance summary.

Read from the weekly bulk file EPA publishes at
https://echo.epa.gov/tools/data-downloads ("ECHO Exporter"), with columns as
EPA's column list of 2025-07-16 documents them. One request fetches the
national ZIP (several hundred megabytes), kept whole and hashed. The records
made from it are a small pilot: Delaware facilities EPA flags as having a
Toxics Release Inventory ID.

These are EPA's own summary figures. A count of enforcement actions or a
compliance status word is what EPA's systems record, at the time of the
file; it is not a finding by this platform, and an action is not a
determination that a violation occurred. EPA says of this data: "the data
quality before November 2000 has not been assessed and should be considered
unknown", and that information "for larger facilities is much more complete
than that for smaller facilities".

A second target reads EPA's federal enforcement case file (ICIS FE&C,
``case_downloads.zip``): one record per case that names a facility in the
pilot state, with its type, status, milestones, law sections and
conclusions. The case name, defendants and free-text summary are not read.

Values are copied as given (numbers and dates stay the source's text).

Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile

URL = "https://echo.epa.gov/files/echodownloads/echo_exporter.zip"
PILOT_STATE = "DE"
IDENTITY = ("REGISTRY_ID", "FAC_NAME", "FAC_STATE", "TRI_FLAG")
SUMMARY = ("FAC_ACTIVE_FLAG", "FAC_INSPECTION_COUNT", "FAC_DATE_LAST_INSPECTION", "FAC_INFORMAL_COUNT",
           "FAC_DATE_LAST_INFORMAL_ACTION", "FAC_FORMAL_ACTION_COUNT", "FAC_DATE_LAST_FORMAL_ACTION",
           "FAC_PENALTY_COUNT", "FAC_TOTAL_PENALTIES", "FAC_QTRS_WITH_NC", "FAC_COMPLIANCE_STATUS")
MAX_FACILITIES = 5000
MAX_MEMBER_BYTES = 8_000_000_000
_REGISTRY_ID = re.compile(r"^\d{6,15}$")


CASES_URL = "https://echo.epa.gov/files/echodownloads/case_downloads.zip"
# The case tables read, with the columns kept from each (EPA's ICIS FE&C download summary).
# Left out on purpose: the case name, the defendants table and the free-text summary. A case
# can name a private person; the case number identifies the case without doing so.
CASE_COLUMNS = ("CASE_NUMBER", "ACTIVITY_TYPE_DESC", "ACTIVITY_STATUS_DESC", "ACTIVITY_STATUS_DATE", "LEAD",
                "FISCAL_YEAR", "ENF_OUTCOME_DESC", "TOTAL_PENALTY_ASSESSED_AMT", "VOLUNTARY_SELF_DISCLOSURE_FLAG")
CASE_LISTS = (
    ("milestones", "CASE_MILESTONES.csv", ("SUB_ACTIVITY_TYPE_DESC", "ACTUAL_DATE")),
    ("law_sections", "CASE_LAW_SECTIONS.csv", ("STATUTE_CODE", "LAW_SECTION_CODE", "LAW_SECTION_DESC")),
    ("conclusions", "CASE_ENFORCEMENT_CONCLUSIONS.csv",
     ("ENF_CONCLUSION_NMBR", "SETTLEMENT_LODGED_DATE", "SETTLEMENT_ENTERED_DATE", "PRIMARY_LAW",
      "FED_PENALTY_ASSESSED_AMT")),
)
MAX_CASES = 5000
_CASE_NUMBER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._/-]{2,24}$")


def _table(archive: zipfile.ZipFile, member: str, needed):
    names = {i.filename.rsplit("/", 1)[-1].upper(): i for i in archive.infolist()}
    info = names.get(member.upper())
    if info is None:
        raise ValueError(f"ECHO cases: the archive has no {member}")
    if info.file_size > MAX_MEMBER_BYTES:
        raise ValueError(f"ECHO cases: {member} claims an implausible size; refused")
    with archive.open(info) as raw:
        reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
        missing = [c for c in needed if c not in (reader.fieldnames or ())]
        if missing:
            raise ValueError(f"ECHO cases: {member} lacks the column(s) {', '.join(missing)}")
        yield from reader


def _kept(row, columns) -> dict:
    return {c: v for c in columns if (v := (row.get(c) or "").strip())}


def _cases(body: bytes) -> list[dict]:
    """Federal enforcement cases that name a facility in the pilot state, one record per case."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(body))
    except zipfile.BadZipFile as e:
        raise ValueError(f"ECHO cases: not a ZIP archive ({e})") from e
    with archive:
        found: dict[str, dict] = {}                     # ACTIVITY_ID -> record under construction
        for row in _table(archive, "CASE_FACILITIES.csv", ("ACTIVITY_ID", "REGISTRY_ID", "FACILITY_NAME", "STATE_CODE")):
            aid, rid = (row.get("ACTIVITY_ID") or "").strip(), (row.get("REGISTRY_ID") or "").strip()
            if (row.get("STATE_CODE") or "").strip().upper() != PILOT_STATE or not aid or not _REGISTRY_ID.match(rid):
                continue                                # another state, or a facility EPA gives no registry id
            fac = {"REGISTRY_ID": rid, **_kept(row, ("FACILITY_NAME",))}
            rec = found.setdefault(aid, {"ACTIVITY_ID": aid, "facilities": []})
            if fac not in rec["facilities"]:
                rec["facilities"].append(fac)
        seen = set()
        for row in _table(archive, "CASE_ENFORCEMENTS.csv", ("ACTIVITY_ID", *CASE_COLUMNS)):
            aid = (row.get("ACTIVITY_ID") or "").strip()
            if aid not in found:
                continue
            if aid in seen:
                raise ValueError(f"ECHO cases: activity {aid} appears twice in CASE_ENFORCEMENTS")
            seen.add(aid)
            found[aid].update(_kept(row, CASE_COLUMNS))
        for field, member, columns in CASE_LISTS:
            for row in _table(archive, member, ("ACTIVITY_ID", *columns)):
                rec = found.get((row.get("ACTIVITY_ID") or "").strip())
                item = _kept(row, columns) if rec is not None else None
                if item and item not in rec.setdefault(field, []):
                    rec[field].append(item)
    out, numbers = [], set()
    for aid in sorted(found):
        rec = found[aid]
        number = rec.get("CASE_NUMBER", "")
        if aid not in seen:
            continue                                    # a facility row whose case is not in the case table
        if not _CASE_NUMBER.match(number) or number in numbers:
            raise ValueError(f"ECHO cases: activity {aid} has a missing, malformed or repeated CASE_NUMBER")
        numbers.add(number)
        rec["facilities"].sort(key=lambda f: f["REGISTRY_ID"])
        for field, _, columns in CASE_LISTS:
            rec[field] = sorted(rec.get(field, []), key=lambda i: tuple(i.get(c, "") for c in columns))
        rec["record_index"] = len(out)
        out.append(rec)
    if len(out) > MAX_CASES:
        raise ValueError(f"ECHO cases: more than {MAX_CASES} cases in the pilot scope; narrow it")
    return out


class EpaEchoAdapter:
    source_id, name, version = "epa-echo", "epa_echo_exporter", "1"
    max_bytes = 800_000_000
    cache_normalized = True
    min_refresh_seconds = 6 * 24 * 3600    # EPA refreshes it weekly

    def requests(self, target) -> list[str]:
        if target.locator == "enforcement-cases":
            return [CASES_URL]
        if target.locator != "facility-search":
            raise ValueError(f"epa-echo has no target {target.locator!r}")
        return [URL]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        if target.locator == "enforcement-cases":
            return _cases(body)
        try:
            archive = zipfile.ZipFile(io.BytesIO(body))
        except zipfile.BadZipFile as e:
            raise ValueError(f"ECHO: not a ZIP archive ({e})") from e
        with archive:
            members = [i for i in archive.infolist() if i.filename.lower().endswith(".csv")
                       and "exporter" in i.filename.lower()]
            if len(members) != 1:
                raise ValueError("ECHO: expected exactly one exporter CSV in the archive")
            if members[0].file_size > MAX_MEMBER_BYTES:
                raise ValueError("ECHO: the exporter file claims an implausible size; refused")
            found: dict[str, dict] = {}
            with archive.open(members[0]) as raw:
                reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
                missing = [c for c in (*IDENTITY, *SUMMARY) if c not in (reader.fieldnames or ())]
                if missing:
                    raise ValueError(f"ECHO: the exporter lacks the column(s) {', '.join(missing)}")
                for n, row in enumerate(reader):
                    if (row.get("FAC_STATE") or "").strip().upper() != PILOT_STATE \
                            or (row.get("TRI_FLAG") or "").strip().upper() != "Y":
                        continue
                    rid, name = (row.get("REGISTRY_ID") or "").strip(), (row.get("FAC_NAME") or "").strip()
                    if not _REGISTRY_ID.match(rid) or not name:
                        raise ValueError(f"ECHO row {n} lacks a valid REGISTRY_ID or a FAC_NAME")
                    if rid in found:
                        raise ValueError(f"ECHO row {n} repeats REGISTRY_ID {rid}")
                    found[rid] = {c: v for c in (*IDENTITY, *SUMMARY) if (v := (row.get(c) or "").strip())}
        if len(found) > MAX_FACILITIES:
            raise ValueError(f"ECHO: more than {MAX_FACILITIES} facilities in the pilot scope; narrow it")
        return [dict(found[rid], record_index=n) for n, rid in enumerate(sorted(found))]

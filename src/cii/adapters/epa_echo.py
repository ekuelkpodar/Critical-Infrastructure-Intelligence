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


class EpaEchoAdapter:
    source_id, name, version = "epa-echo", "epa_echo_exporter", "1"
    max_bytes = 800_000_000
    cache_normalized = True
    min_refresh_seconds = 6 * 24 * 3600    # EPA refreshes it weekly

    def requests(self, target) -> list[str]:
        if target.locator != "facility-search":
            raise ValueError(f"epa-echo has no target {target.locator!r}")
        return [URL]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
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

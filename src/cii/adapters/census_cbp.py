"""Census County Business Patterns: the state file.

Written from the Census Bureau's state record layout (the newest published
is for 2020: .../cbp/technical-documentation/records-layouts/2020_record_layouts/state-layout-2020.txt,
read 2026-12-09). No layout is published for the year fetched, so the
file's own header is checked and a file without the columns below is
refused. One request, for the bulk file; the API and its key are not used.

The pilot keeps one state, all establishments together (legal form "-"),
and industries at three levels: the total, each two-digit sector and each
three-digit subsector. These are counts by industry. No establishment is
named in the file, and the size-class columns are not read.

The Bureau adds noise to employment and payroll and flags each figure.
Flag N means "Not available or not comparable. Employment or payroll field
set to zero": that zero is the Bureau's placeholder, not a figure, so the
value is dropped and only the flag is kept.

Use limit recorded by the owner: non-commercial research and internal use.
The Bureau's terms forbid using its data to identify any person or business.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile

YEAR = "2023"
URL = f"https://www2.census.gov/programs-surveys/cbp/datasets/{YEAR}/cbp{YEAR[2:]}st.zip"
MEMBER = f"cbp{YEAR[2:]}st.txt"
PILOT_STATE_FIPS = "10"
ALL_LEGAL_FORMS = "-"
KEYS = ("FIPSTATE", "NAICS", "LFO")
FIGURES = (("EMP", "EMP_NF"), ("QP1", "QP1_NF"), ("AP", "AP_NF"))     # each figure and its noise flag
COLUMNS = ("EST", *(c for pair in FIGURES for c in pair))
NOISE_FLAGS = ("G", "H", "J", "N")
NOT_AVAILABLE = "N"
MAX_MEMBER_BYTES = 400_000_000
_LEVELS = re.compile(r"^(?:------|\d{2}----|\d{3}///)$")           # total, sector, subsector
_WHOLE = re.compile(r"^\d+$")


class CensusCbpAdapter:
    source_id, name, version = "census-cbp", "census_cbp_state", "1"
    max_bytes = 60_000_000
    min_refresh_seconds = 30 * 24 * 3600   # an annual file

    def requests(self, target) -> list[str]:
        if target.locator != "cbp":
            raise ValueError(f"census-cbp has no target {target.locator!r}")
        return [URL]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        try:
            archive = zipfile.ZipFile(io.BytesIO(body))
        except zipfile.BadZipFile as e:
            raise ValueError(f"CBP: not a ZIP archive ({e})") from e
        with archive:
            names = {i.filename.rsplit("/", 1)[-1].lower(): i for i in archive.infolist()}
            info = names.get(MEMBER)
            if info is None:
                raise ValueError(f"CBP: the archive has no {MEMBER}")
            if info.file_size > MAX_MEMBER_BYTES:
                raise ValueError(f"CBP: {MEMBER} claims an implausible size; refused")
            out = {}
            with archive.open(info) as raw:
                reader = csv.reader(io.TextIOWrapper(raw, encoding="latin-1", newline=""))
                head = [h.strip().upper() for h in next(reader, [])]
                missing = [c for c in (*KEYS, *COLUMNS) if c not in head]
                if missing:
                    raise ValueError(f"CBP: {MEMBER} lacks the column(s) {', '.join(missing)}")
                at = {c: head.index(c) for c in (*KEYS, *COLUMNS)}
                for n, line in enumerate(reader):
                    if len(line) != len(head):
                        raise ValueError(f"CBP row {n} has {len(line)} fields where the header has {len(head)}")
                    row = {c: line[i].strip() for c, i in at.items()}
                    if row["FIPSTATE"] != PILOT_STATE_FIPS or row["LFO"] != ALL_LEGAL_FORMS or not _LEVELS.match(row["NAICS"]):
                        continue
                    if row["NAICS"] in out:
                        raise ValueError(f"CBP: industry {row['NAICS']} appears twice for the pilot state")
                    if not _WHOLE.match(row["EST"]):
                        raise ValueError(f"CBP row {n}: the establishment count is not a whole number")
                    rec = {"YEAR": YEAR, "FIPSTATE": row["FIPSTATE"], "NAICS": row["NAICS"], "EST": int(row["EST"])}
                    for value, flag in FIGURES:
                        if row[flag] not in NOISE_FLAGS or not _WHOLE.match(row[value]):
                            raise ValueError(f"CBP row {n}: {value} or its flag is not as the layout describes")
                        rec[flag] = row[flag]
                        if row[flag] != NOT_AVAILABLE:      # with N the Bureau writes a zero that is not a figure
                            rec[value] = int(row[value])
                    out[row["NAICS"]] = rec
        if "------" not in out:
            raise ValueError("CBP: the pilot state has no total row; the file is not what was expected")
        return [dict(out[k], record_index=n) for n, k in enumerate(sorted(out))]

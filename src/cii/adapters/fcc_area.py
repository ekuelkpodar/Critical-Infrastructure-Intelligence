"""FCC open data portal: the June 2021 fixed broadband area table, national and state rows only.

Written from the portal's catalogue entry for "Area Table June 2021 Status
V1" (opendata.fcc.gov, dataset xvwq-qtaj, licence given as "Public Domain
U.S. Government", read 2026-12-09) and the column list the portal's API
gives for it. The table is "summary data of fixed broadband coverage by
geographic area": for an area, a set of technologies and a speed, the
population with no provider, one, two, or three or more. No provider is
named anywhere in it.

The table also has rows for counties, places, congressional districts,
metropolitan areas and tribal areas. A count of people with one provider
or none in a small area starts to describe where service depends on a
single company, so those rows are never asked for, and a row of any such
type in an answer is refused. Two technology groupings are asked for: all
six technologies together, and all but satellite.

The data is old on purpose of the source: the portal says it reflects June
2021 and points to a newer map for anything more recent.

The owner approved this source for national and state rows only.
Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import json
import re
import urllib.parse

BASE = "https://opendata.fcc.gov/resource/xvwq-qtaj.json"
AS_OF = "2021-06"
AREA_TYPES = ("nation", "state")
TECH = ("acfosw", "acfow")                 # every technology together; every technology but satellite
DIMENSIONS = ("type", "id", "tech", "urban_rural", "tribal_non", "speed")
POPULATIONS = ("has_0", "has_1", "has_2", "has_3more")
FIELDS = DIMENSIONS + POPULATIONS
LIMIT = 5000
WHERE = ("type in(" + ",".join(f"'{t}'" for t in AREA_TYPES) + ") and tech in(" + ",".join(f"'{t}'" for t in TECH) + ")")
_AREA_ID = {"nation": re.compile(r"^0$"), "state": re.compile(r"^\d{2}$")}
_CODES = {"urban_rural": ("R", "U"), "tribal_non": ("N", "T"), "tech": TECH}
_SPEED = re.compile(r"^\d{1,4}(?:\.\d{1,2})?$")
_WHOLE = re.compile(r"^\d{1,10}$")


class FccAreaTableAdapter:
    source_id, name, version = "fcc-opendata", "fcc_area_table_2021", "1"
    max_bytes = 2_000_000
    min_interval_seconds = 2
    min_refresh_seconds = 30 * 24 * 3600   # the table has not changed since 2022

    def requests(self, target) -> list[str]:
        if target.locator != "area-table-june-2021":
            raise ValueError(f"fcc-opendata has no adapter for target {target.locator!r}")
        count = {"$select": "count(*) as row_count", "$where": WHERE, "$limit": "1"}
        rows = {"$select": ",".join(FIELDS), "$where": WHERE, "$order": ",".join(DIMENSIONS), "$limit": str(LIMIT)}
        return [BASE + "?" + urllib.parse.urlencode(q) for q in (count, rows)]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        if len(bodies) != 2:
            raise ValueError("FCC area table: a count and one page of rows are expected")
        head, rows = (json.loads(b) for b in bodies)
        if not (isinstance(head, list) and len(head) == 1 and isinstance(head[0], dict) and set(head[0]) == {"row_count"}
                and isinstance(head[0]["row_count"], str) and _WHOLE.match(head[0]["row_count"])) or not isinstance(rows, list):
            raise ValueError("FCC area table: the responses are not a count and a list of rows")
        total = int(head[0]["row_count"])
        if len(rows) >= LIMIT or len(rows) != total:
            raise ValueError(f"FCC area table: {len(rows)} rows received, the portal counts {total}; refused")
        out = {}
        for n, row in enumerate(rows):
            if not isinstance(row, dict) or not set(DIMENSIONS) <= set(row) or not set(row) <= set(FIELDS):
                raise ValueError(f"FCC area table row {n} does not have the columns asked for, or has others")
            if not all(isinstance(v, str) for v in row.values()):
                raise ValueError(f"FCC area table row {n} has a value that is not text")
            if row["type"] not in AREA_TYPES:
                # A county, place, district or tribal-area row would describe a small area: refused, not skipped.
                raise ValueError(f"FCC area table row {n} is for a {row['type']!r} area, which is never asked for")
            if not _AREA_ID[row["type"]].match(row["id"]):
                raise ValueError(f"FCC area table row {n}: {row['id']!r} is not a {row['type']} id")
            for column, allowed in _CODES.items():
                if row[column] not in allowed:
                    raise ValueError(f"FCC area table row {n}: {column} is {row[column]!r}")
            if not _SPEED.match(row["speed"]):
                raise ValueError(f"FCC area table row {n}: speed is {row['speed']!r}")
            ident = "/".join((AS_OF, *(row[c] for c in DIMENSIONS)))
            if ident in out:
                raise ValueError(f"FCC area table: the group {ident} appears twice")
            rec = {"coverage_id": ident, "as_of": AS_OF, **{c: row[c] for c in DIMENSIONS}}
            for column in POPULATIONS:
                if column in row and row[column].strip():       # a blank stays absent; it is not a zero
                    if not _WHOLE.match(row[column]):
                        raise ValueError(f"FCC area table row {n}: {column} is not a whole number")
                    rec[column] = int(row[column])
            out[ident] = rec
        return [dict(out[k], record_index=n) for n, k in enumerate(sorted(out))]

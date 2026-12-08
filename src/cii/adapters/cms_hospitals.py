"""CMS Provider Data: Hospital General Information.

Written from CMS's Provider Data Catalog documentation
(https://data.cms.gov/provider-data/about, read 2026-12-07) and the answer
the datastore gave to two small requests on 2026-12-08. One request asks for
the hospitals of the pilot state and only the columns named below.

Values are copied as CMS gives them, including its own "Not Available".
Street address, ZIP code and telephone number are not requested. Neither
are the counts of quality measures a hospital did better or worse on: this
is an inventory, not a comparison of hospitals.

CMS's delivery network refuses a client it does not recognise, including
this collector's plain name. The owner decided (2026-12-08) that requests
to CMS name both the library that makes them and the collector. Both parts
are true; nothing pretends to be a browser.

Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.parse

DATASET = "xubh-q36u"                     # "Hospital General Information" in CMS's catalogue
BASE = f"https://data.cms.gov/provider-data/api/1/datastore/query/{DATASET}/0"
PILOT_STATE = "DE"
PROPERTIES = ("facility_id", "facility_name", "citytown", "state", "countyparish", "hospital_type",
              "hospital_ownership", "emergency_services", "meets_criteria_for_birthing_friendly_designation",
              "hospital_overall_rating", "hospital_overall_rating_footnote")
MAX_ROWS = 1500                           # CMS: "a maximum of 1,500 entries" per call
_ID = re.compile(r"^[0-9A-Z]{6}$")


class CmsHospitalAdapter:
    source_id, name, version = "cms-provider-data", "cms_hospital_general", "1"
    max_bytes = 5_000_000
    min_refresh_seconds = 24 * 3600
    user_agent = f"Python-urllib/{sys.version_info.major}.{sys.version_info.minor} cii-collector/0.1"

    def requests(self, target) -> list[str]:
        if target.locator != "hospital-general-information":
            raise ValueError(f"cms-provider-data has no adapter for target {target.locator!r}")
        q = [("conditions[0][property]", "state"), ("conditions[0][value]", PILOT_STATE), ("conditions[0][operator]", "="),
             *((f"properties[{n}]", p) for n, p in enumerate(PROPERTIES)),
             ("sorts[0][property]", "facility_id"), ("sorts[0][order]", "asc"),
             ("limit", str(MAX_ROWS)), ("offset", "0"), ("count", "true"), ("schema", "false"), ("keys", "true")]
        return [BASE + "?" + urllib.parse.urlencode(q)]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        doc = json.loads(body)
        if not isinstance(doc, dict) or not isinstance(doc.get("results"), list):
            raise ValueError("CMS: the response is not the documented results list")
        total, rows = doc.get("count"), doc["results"]
        if isinstance(total, bool) or not isinstance(total, int) or total != len(rows):
            # More than one call's worth, or a short page: either way the copy would be partial without saying so.
            raise ValueError(f"CMS: the response says {total!r} hospitals and carries {len(rows)}")
        out, seen = [], set()
        for n, row in enumerate(rows):
            if not isinstance(row, dict):
                raise ValueError(f"CMS row {n} is not an object")
            fid, name = str(row.get("facility_id", "")).strip(), row.get("facility_name")
            if not _ID.match(fid) or fid in seen or not isinstance(name, str) or not name.strip():
                raise ValueError(f"CMS row {n} has a missing, malformed or repeated facility id, or no name")
            if str(row.get("state", "")).upper() != PILOT_STATE:
                raise ValueError(f"CMS row {n} is outside the state asked for")
            seen.add(fid)
            # Only the columns asked for are kept, whatever the response carries; a blank stays absent.
            rec = {k: row[k].strip() for k in PROPERTIES if k != "facility_id" and isinstance(row.get(k), str) and row[k].strip()}
            out.append({"facility_id": fid, **rec})
        out.sort(key=lambda r: r["facility_id"])
        return [dict(r, record_index=n) for n, r in enumerate(out)]

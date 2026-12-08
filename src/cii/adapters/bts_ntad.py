"""BTS National Transportation Atlas Database: Aviation Facilities.

Written from the layer's own description, read 2026-12-08 at
https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_Aviation_Facilities/FeatureServer/0
(found through the BTS catalogue at geodata.bts.gov). The layer repeats the
FAA's airport facility records. Two requests: the count of the pilot's
facilities, then their rows. A copy whose rows do not match that count, or
that the service says it cut short, is refused.

The pilot is public-use facilities in one state. Private-use landing sites
are left out: many carry a private person's name. Only the columns below
are asked for. Not asked for: position, elevation, telephone numbers, fuel
and services, lighting, inspection details and military landing flags. No
geometry is requested.

Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import json
import re
import urllib.parse

BASE = ("https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/"
        "NTAD_Aviation_Facilities/FeatureServer/0/query")
PILOT_STATE = "DE"
PUBLIC_USE = "PU"
WHERE = f"STATE_CODE='{PILOT_STATE}' AND FACILITY_USE_CODE='{PUBLIC_USE}'"
FIELDS = ("SITE_NO", "ARPT_ID", "ARPT_NAME", "ICAO_ID", "SITE_TYPE_CODE", "STATE_CODE", "CITY", "COUNTY_NAME",
          "OWNERSHIP_TYPE_CODE", "FACILITY_USE_CODE", "ARPT_STATUS", "FAR_139_TYPE_CODE", "FAR_139_CARRIER_SER_CODE",
          "NASP_CODE", "TWR_TYPE_CODE", "ACTIVATION_DATE", "EFF_DATE")
MAX_ROWS = 2000                           # the layer's own maxRecordCount
_SITE = re.compile(r"^[0-9]{1,6}\.[0-9]{0,3}$")


class BtsAviationAdapter:
    source_id, name, version = "bts", "bts_ntad_aviation_facilities", "1"
    max_bytes = 5_000_000
    min_interval_seconds = 2
    min_refresh_seconds = 24 * 3600

    def requests(self, target) -> list[str]:
        if target.locator != "ntad-aviation-facilities":
            raise ValueError(f"bts has no adapter for target {target.locator!r}")
        count = {"where": WHERE, "returnCountOnly": "true", "f": "json"}
        rows = {"where": WHERE, "returnCountOnly": "false", "outFields": ",".join(FIELDS), "returnGeometry": "false",
                "orderByFields": "SITE_NO", "resultRecordCount": str(MAX_ROWS), "f": "json"}
        return [BASE + "?" + urllib.parse.urlencode(q) for q in (count, rows)]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        if len(bodies) != 2:
            raise ValueError("BTS: a count and a page of rows are expected")
        head, doc = (json.loads(b) for b in bodies)
        total = head.get("count") if isinstance(head, dict) else None
        rows = doc.get("features") if isinstance(doc, dict) else None
        if isinstance(total, bool) or not isinstance(total, int) or not isinstance(rows, list):
            raise ValueError("BTS: the responses are not the documented count and features")
        if total != len(rows) or total >= MAX_ROWS:
            # The service marks a page it cut short only loosely, so the count asked for first is what is trusted.
            raise ValueError(f"BTS: the service counts {total} facilities and the page carries {len(rows)}")
        out, seen = [], set()
        for n, item in enumerate(rows):
            row = item.get("attributes") if isinstance(item, dict) else None
            if not isinstance(row, dict):
                raise ValueError(f"BTS row {n} has no attributes")
            site, name = str(row.get("SITE_NO") or "").strip(), row.get("ARPT_NAME")
            if not _SITE.match(site) or site in seen or not isinstance(name, str) or not name.strip():
                raise ValueError(f"BTS row {n} has a missing, malformed or repeated site number, or no name")
            if row.get("STATE_CODE") != PILOT_STATE or row.get("FACILITY_USE_CODE") != PUBLIC_USE:
                raise ValueError(f"BTS row {n} is outside the state and use asked for")
            seen.add(site)
            # Only the columns asked for are kept, whatever the response carries; a blank stays absent.
            rec = {k: row[k].strip() for k in FIELDS if k != "SITE_NO" and isinstance(row.get(k), str) and row[k].strip()}
            out.append({"SITE_NO": site, **rec})
        out.sort(key=lambda r: r["SITE_NO"])
        return [dict(r, record_index=n) for n, r in enumerate(out)]

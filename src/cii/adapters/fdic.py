"""FDIC BankFind: insured institutions, from the FDIC's public API.

Written from the FDIC's API documentation and institution field definitions
(https://api.fdic.gov/banks/docs/, read 2026-12-08). One request returns
every institution, open or closed, whose main office is in the pilot state,
with only the fields named below. The API calls itself beta.

Values are copied as the API gives them. Assets and deposits are in
thousands of dollars, as the FDIC reports them, for the report date given.
Street addresses and web addresses are not requested.

Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import json
import re
import urllib.parse

BASE = "https://api.fdic.gov/banks/institutions"
PILOT_STATE = "DE"
FIELDS = ("CERT", "NAME", "ACTIVE", "CITY", "STALP", "BKCLASS", "REGAGNT", "CHRTAGNT", "CHARTER", "ESTYMD", "INSDATE",
          "ENDEFYMD", "ASSET", "DEP", "OFFICES", "REPDTE", "DATEUPDT", "FED_RSSD", "RSSDHCR", "NAMEHCR", "SPECGRPN", "CB")
MAX_RECORDS = 10000                       # the API's own ceiling for one call
_CERT = re.compile(r"^\d{1,7}$")


class FdicAdapter:
    source_id, name, version = "fdic-bankfind", "fdic_institutions", "1"
    max_bytes = 30_000_000
    min_refresh_seconds = 24 * 3600

    def requests(self, target) -> list[str]:
        if target.locator != "institutions":
            raise ValueError(f"fdic-bankfind has no target {target.locator!r}")
        q = {"filters": f"STALP:{PILOT_STATE}", "fields": ",".join(FIELDS), "sort_by": "CERT", "sort_order": "ASC",
             "limit": str(MAX_RECORDS), "offset": "0", "format": "json"}
        return [BASE + "?" + urllib.parse.urlencode(q)]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        doc = json.loads(body)
        if not isinstance(doc, dict) or not isinstance(doc.get("meta"), dict) or not isinstance(doc.get("data"), list):
            raise ValueError("FDIC: the response is not the documented meta and data")
        total, items = doc["meta"].get("total"), doc["data"]
        if not isinstance(total, int) or total != len(items):
            # More than one call's worth, or a short page: either way the copy would be partial without saying so.
            raise ValueError(f"FDIC: the response says {total!r} institutions and carries {len(items)}")
        out, seen = [], set()
        for n, item in enumerate(items):
            row = item.get("data") if isinstance(item, dict) else None
            if not isinstance(row, dict):
                raise ValueError(f"FDIC entry {n} has no data object")
            cert, name = str(row.get("CERT", "")).strip(), row.get("NAME")
            if not _CERT.match(cert) or cert in seen or not isinstance(name, str) or not name.strip():
                raise ValueError(f"FDIC entry {n} has a missing, malformed or repeated CERT, or no NAME")
            if str(row.get("STALP", "")).upper() != PILOT_STATE:
                raise ValueError(f"FDIC entry {n} is outside the state asked for")
            seen.add(cert)
            rec = {k: row[k] for k in FIELDS if row.get(k) is not None and row.get(k) != "" and k != "CERT"
                   and isinstance(row[k], (str, int, float)) and not isinstance(row[k], bool)}
            out.append({"CERT": cert, **rec})
        out.sort(key=lambda r: int(r["CERT"]))
        return [dict(r, record_index=n) for n, r in enumerate(out)]

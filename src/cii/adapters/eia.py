"""EIA Open Data, API v2: plant-level generation by fuel.

Written from EIA's documented URL pattern (see docs/source-review). The
route and field names below were not confirmed against the live API when
this was written, because every call needs a key. The key travels in the
``X-Api-Key`` header, never in the URL. One request, the newest
annual rows first, capped at the source's own 5,000-row limit, so the
result is a bounded sample and says how many rows the source reports in all.

Attribution asked by the source: "Source: U.S. Energy Information
Administration" with a date. Content must not be modified and still be
attributed to EIA; values are passed through as given.
"""
from __future__ import annotations

import json
import urllib.parse

BASE = "https://api.eia.gov/v2"
ROUTE = "electricity/facility-fuel"
ROWS = 5000
QUERY = (("frequency", "annual"), ("data[0]", "generation"), ("sort[0][column]", "period"),
         ("sort[0][direction]", "desc"), ("offset", "0"), ("length", str(ROWS)))
REQUIRED = ("period", "plantCode")
SCALARS = (str, int, float)


class EiaAdapter:
    source_id, name, version = "eia", "eia_facility_fuel", "1"
    key_env, key_required = "CII_EIA_KEY", True

    def requests(self, target) -> list[str]:
        if target.locator != "v2":
            raise ValueError(f"eia has no target {target.locator!r}")
        return [f"{BASE}/{ROUTE}/data/?" + urllib.parse.urlencode(QUERY)]

    @staticmethod
    def headers(key: str) -> dict:
        # Seen on 2026-12-07: the API answers API_KEY_INVALID (not MISSING) to a made-up key in
        # this header, so it reads the key from here and the URL can stay free of it.
        return {"X-Api-Key": key}

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        doc = json.loads(body)
        resp = doc.get("response") if isinstance(doc, dict) else None
        rows = resp.get("data") if isinstance(resp, dict) else None
        if not isinstance(rows, list) or len(rows) > ROWS:
            raise ValueError("EIA: unexpected response envelope")
        try:
            total = int(resp.get("total"))
        except (TypeError, ValueError):
            total = None
        out = []
        for n, row in enumerate(rows):
            if not isinstance(row, dict) or any(row.get(k) in (None, "") for k in REQUIRED):
                raise ValueError(f"EIA row {n} lacks {', '.join(REQUIRED)}")
            rec = {k: v for k, v in row.items() if isinstance(k, str) and isinstance(v, SCALARS) and not isinstance(v, bool)}
            rec.update(route=ROUTE, record_index=n, source_total=total, truncated=total is None or total > len(rows))
            out.append(rec)
        return out

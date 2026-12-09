"""GSA Inventory of Owned and Leased Properties: counts only.

Written from GSA's catalogue entry for the inventory (catalog.data.gov,
identifier GSA-4495, licence CC0, read 2026-12-09), GSA's own web app
(https://www.iolp.gsa.gov/iolp/) and the description the app's data
service gives of itself. That service ("IOLP Data Service for production
viewer", updated weekly) is what the app reads.

The inventory lists real federal sites with addresses, positions and
contact names. None of that is asked for. Two requests go to the buildings
layer: the number of assets, and that number broken down by state, by
GSA's owned-or-leased indicator and by asset type, counted by the service
itself. No row about a single asset is requested, so none is received,
stored or loaded.

The owner approved this source for counts by state only.
Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import json
import urllib.parse

BASE = "https://services1.arcgis.com/eBupDfPlEJK3mdAm/arcgis/rest/services/IOLP_NEW/FeatureServer/0/query"
GROUP = ("STATE_CD", "OWNED_OR_LEASED_INDICATOR", "Real_Property_Asset_type")
COUNT = "ASSET_COUNT"
MAX_GROUPS = 2000


class GsaInventoryCountsAdapter:
    source_id, name, version = "gsa-buildings", "gsa_iolp_counts", "1"
    max_bytes = 1_000_000
    min_interval_seconds = 2
    min_refresh_seconds = 24 * 3600

    def requests(self, target) -> list[str]:
        if target.locator != "iolp-asset-counts":
            raise ValueError(f"gsa-buildings has no adapter for target {target.locator!r}")
        total = {"where": "1=1", "returnCountOnly": "true", "f": "json"}
        stats = [{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": COUNT}]
        groups = {"where": "1=1", "returnCountOnly": "false", "groupByFieldsForStatistics": ",".join(GROUP),
                  "outStatistics": json.dumps(stats, separators=(",", ":")), "orderByFields": ",".join(GROUP),
                  "returnGeometry": "false", "f": "json"}
        return [BASE + "?" + urllib.parse.urlencode(q) for q in (total, groups)]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        if len(bodies) != 2:
            raise ValueError("GSA: a count and one grouped answer are expected")
        head, doc = (json.loads(b) for b in bodies)
        total = head.get("count") if isinstance(head, dict) else None
        rows = doc.get("features") if isinstance(doc, dict) else None
        if isinstance(total, bool) or not isinstance(total, int) or not isinstance(rows, list):
            raise ValueError("GSA: the responses are not a count and grouped counts")
        if doc.get("exceededTransferLimit") or len(rows) >= MAX_GROUPS:
            raise ValueError("GSA: the grouped answer was cut short; refused")
        out = {}
        for n, item in enumerate(rows):
            row = item.get("attributes") if isinstance(item, dict) else None
            if not isinstance(row, dict) or set(row) != {*GROUP, COUNT}:
                # Anything beyond the three grouping values and the count would be detail about assets: refused.
                raise ValueError(f"GSA row {n} is not a grouped count of the three fields asked for")
            count = row[COUNT]
            if isinstance(count, bool) or not isinstance(count, int) or count < 1:
                raise ValueError(f"GSA row {n} has no positive count")
            rec = {"asset_count": count}
            for column, name in zip(GROUP, ("state_code", "owned_or_leased_indicator", "asset_type")):
                value = row[column]
                if value is not None and (not isinstance(value, str) or len(value) > 40):
                    raise ValueError(f"GSA row {n}: {column} is not a short code")
                if value is not None and value.strip():
                    rec[name] = value.strip()            # a blank group stays without the value; it is still counted
            ident = "/".join(rec.get(k, "-") for k in ("state_code", "owned_or_leased_indicator", "asset_type"))
            if ident in out:
                raise ValueError(f"GSA: the group {ident} appears twice")
            out[ident] = {"count_id": ident, **rec}
        if sum(r["asset_count"] for r in out.values()) != total:
            raise ValueError(f"GSA: the groups add up to {sum(r['asset_count'] for r in out.values())}, "
                             f"the service counts {total}; refused")
        return [dict(out[k], record_index=n) for n, k in enumerate(sorted(out))]

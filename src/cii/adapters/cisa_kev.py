"""CISA Known Exploited Vulnerabilities catalog.

Written from CISA's published feed URL and JSON schema (see
docs/source-review). Tested on a synthetic file only; never run against the
live feed. The payload is untrusted: anything not matching the schema's
required shape is refused whole.
"""
from __future__ import annotations

import json
import re

FEED = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
REQUIRED_TOP = ("catalogVersion", "dateReleased", "count", "vulnerabilities")
REQUIRED_ITEM = ("cveID", "vendorProject", "product", "vulnerabilityName", "dateAdded",
                 "shortDescription", "requiredAction", "dueDate")
OPTIONAL_ITEM = ("knownRansomwareCampaignUse", "notes", "cwes")
_CVE = re.compile(r"^CVE-\d{4}-\d{4,}$")


class CisaKevAdapter:
    source_id, name, version = "cisa-kev", "cisa_kev", "1"

    def requests(self, target) -> list[str]:
        if target.locator != "kev-catalog":
            raise ValueError(f"cisa-kev has no target {target.locator!r}")
        return [FEED]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        doc = json.loads(body)
        if not isinstance(doc, dict) or any(k not in doc for k in REQUIRED_TOP):
            raise ValueError("KEV feed is missing required top-level fields")
        items = doc["vulnerabilities"]
        if not isinstance(items, list) or doc["count"] != len(items):
            raise ValueError("KEV feed count does not match the number of entries")
        out, seen = [], set()
        for n, item in enumerate(items):
            missing = [k for k in REQUIRED_ITEM if not isinstance(item.get(k), str)]
            if missing:
                raise ValueError(f"KEV entry {n} is missing {', '.join(missing)}")
            if not _CVE.match(item["cveID"]) or item["cveID"] in seen:
                raise ValueError(f"KEV entry {n} has an invalid or repeated cveID")
            seen.add(item["cveID"])
            rec = {k: item[k] for k in REQUIRED_ITEM}
            rec.update({k: item[k] for k in OPTIONAL_ITEM if k in item})
            rec["catalog_version"] = str(doc["catalogVersion"])
            rec["record_index"] = n
            out.append(rec)
        return out

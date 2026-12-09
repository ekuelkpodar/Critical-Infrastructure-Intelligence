"""USACE National Inventory of Dams: summary counts only.

Written from the inventory's API specification
(https://nid.sec.usace.army.mil/api/developer/json, read 2026-12-09), the
request the inventory's own website makes for its front page, and the
answer the endpoint gave for one state.

A record about a single dam carries its hazard potential classification,
condition assessment, emergency-plan status, risk notes, position and
owner names. No such record is ever requested. Two requests ask the
inventory's own summary endpoint for counts: one for the nation and one
for the pilot state.

Of what a summary carries, only these are read: the number of dam systems,
and that number by primary purpose, owner category, dam type and decade
completed. The summary also carries counts by hazard class and
emergency-plan status, an incident count and several percentages. They
stay in the stored copy of the answer and are never read into a record.

The owner approved a narrow inventory. No statement on reuse was found on
the source. Use limit recorded by the owner: non-commercial research and
internal use.
"""
from __future__ import annotations

import json
import re

BASE = "https://nid.sec.usace.army.mil/api/context-summaries/"
PILOT_STATE = "DE"
CONTEXTS = (("nation", "usa"), ("state", PILOT_STATE))
GROUPS = ("purpose", "owner", "type", "year")           # the only breakdowns read; see the module docstring
TOTAL = "totalNumberOfSystems"
_CATEGORY = re.compile(r"^[A-Za-z0-9]+$")


def _count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _flat(doc: dict) -> dict:
    """The summary as dotted keys, whether the source nests its breakdowns or writes the dots itself."""
    out = {}
    for key, value in doc.items():
        if isinstance(value, dict):
            out.update({f"{key}.{k}": v for k, v in value.items()})
        else:
            out[key] = value
    return out


class NidSummaryCountsAdapter:
    source_id, name, version = "usace-nid", "usace_nid_summary_counts", "1"
    max_bytes = 200_000
    min_interval_seconds = 2
    min_refresh_seconds = 24 * 3600

    def requests(self, target) -> list[str]:
        if target.locator != "context-summaries":
            raise ValueError(f"usace-nid has no adapter for target {target.locator!r}")
        return [f"{BASE}{name}/{key}" for name, key in CONTEXTS]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        if len(bodies) != len(CONTEXTS):
            raise ValueError("NID: one summary per context is expected")
        out = []
        for page, ((name, key), body) in enumerate(zip(CONTEXTS, bodies)):
            doc = json.loads(body)
            if not isinstance(doc, dict):
                raise ValueError("NID: a summary is not a JSON object")
            flat = _flat(doc)
            context, context_key = flat.get("contextName"), flat.get("contextKey")
            if (not isinstance(context, str) or not isinstance(context_key, str)
                    or context.lower() != name or context_key.lower() != key.lower()):
                raise ValueError(f"NID: the summary is not for {name}/{key}")
            if not _count(flat.get(TOTAL)):
                raise ValueError(f"NID {name}/{key}: no count of dam systems")
            base = {"context": context, "context_key": context_key, "page": page}
            ident = f"{context}/{context_key}"
            out.append({"count_id": f"{ident}/total", **base, "group": "total", "count": flat[TOTAL]})
            for group in GROUPS:
                cells = {k.split(".", 1)[1]: v for k, v in flat.items() if k.startswith(group + ".")}
                if not cells:
                    raise ValueError(f"NID {name}/{key}: no counts by {group}")
                for category, count in sorted(cells.items()):
                    if not _CATEGORY.match(category) or not _count(count):
                        raise ValueError(f"NID {name}/{key}: {group}.{category} is not a named count")
                    out.append({"count_id": f"{ident}/{group}/{category}", **base, "group": group,
                                "category": category, "count": count})
        return [dict(r, record_index=n) for n, r in enumerate(out)]

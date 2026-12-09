"""OpenFEMA: Disaster Declarations Summaries, version 2.

Written from FEMA's dataset page and API notes
(https://www.fema.gov/openfema-data-page/disaster-declarations-summaries-v2,
https://www.fema.gov/about/openfema/api, read 2026-12-09) and the answer the
endpoint gave to one two-row request. One request asks for the pilot
state's rows and the count; a page that does not carry the count is refused.

The source has one row per declaration and designated area. Rows are
grouped here into one record per declaration, with its areas listed. If two
rows of one declaration disagree about the declaration itself, the copy is
refused, not reconciled.

No row is about a person. Assistance registrations and claims are other
datasets and are not read.

FEMA's terms: statistical research or reporting use only; no attempt to
identify individuals; FEMA's notice shown; copies destroyed if FEMA asks.
Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import json
import re
import urllib.parse

BASE = "https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries"
ENTITY = "DisasterDeclarationsSummaries"
PILOT_STATE = "DE"
DECLARATION = ("disasterNumber", "state", "declarationType", "declarationDate", "fyDeclared", "incidentType",
               "declarationTitle", "ihProgramDeclared", "iaProgramDeclared", "paProgramDeclared", "hmProgramDeclared",
               "incidentBeginDate", "incidentEndDate", "tribalRequest", "fipsStateCode", "region",
               "designatedIncidentTypes")
AREA = ("fipsCountyCode", "placeCode", "designatedArea")
SELECT = ("femaDeclarationString", *DECLARATION, *AREA)
MAX_ROWS = 10000                          # the API's ceiling for one call
_ID = re.compile(r"^[A-Z]{2}-\d{1,5}-[A-Z]{2}$")


def _plain(v):
    return v is not None and v != "" and isinstance(v, (str, int, float, bool))


class OpenFemaDeclarationsAdapter:
    source_id, name, version = "fema", "openfema_disaster_declarations", "1"
    max_bytes = 20_000_000
    min_refresh_seconds = 24 * 3600

    def requests(self, target) -> list[str]:
        if target.locator != "disaster-declarations":
            raise ValueError(f"fema has no adapter for target {target.locator!r}")
        q = {"$filter": f"state eq '{PILOT_STATE}'", "$select": ",".join(SELECT), "$top": str(MAX_ROWS), "$skip": "0",
             "$count": "true", "$orderby": "declarationDate,femaDeclarationString,placeCode", "$format": "json"}
        return [BASE + "?" + urllib.parse.urlencode(q)]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        doc = json.loads(body)
        meta = doc.get("metadata") if isinstance(doc, dict) else None
        rows = doc.get(ENTITY) if isinstance(doc, dict) else None
        if not isinstance(meta, dict) or not isinstance(rows, list):
            raise ValueError("OpenFEMA: the response is not the documented metadata and rows")
        total = meta.get("count")
        if isinstance(total, bool) or not isinstance(total, int) or total != len(rows) or total >= MAX_ROWS:
            raise ValueError(f"OpenFEMA: the response counts {total!r} rows and carries {len(rows)}")
        out: dict[str, dict] = {}
        for n, row in enumerate(rows):
            ident = row.get("femaDeclarationString") if isinstance(row, dict) else None
            if not isinstance(ident, str) or not _ID.match(ident) or row.get("state") != PILOT_STATE:
                raise ValueError(f"OpenFEMA row {n} has no well-formed declaration string, or is outside the state asked for")
            head = {k: row[k] for k in DECLARATION if _plain(row.get(k))}
            area = {k: row[k] for k in AREA if _plain(row.get(k))}
            if not area.get("designatedArea"):
                raise ValueError(f"OpenFEMA row {n} names no designated area")
            rec = out.setdefault(ident, {"femaDeclarationString": ident, **head, "designatedAreas": []})
            if {k: rec[k] for k in rec if k in DECLARATION} != head:
                raise ValueError(f"OpenFEMA: rows of {ident} disagree about the declaration; refused, not reconciled")
            if area in rec["designatedAreas"]:
                raise ValueError(f"OpenFEMA: {ident} lists the same area twice")
            rec["designatedAreas"].append(area)
        for rec in out.values():
            rec["designatedAreas"].sort(key=lambda a: (a.get("placeCode", ""), a["designatedArea"]))
        ordered = sorted(out.values(), key=lambda r: (r.get("declarationDate", ""), r["femaDeclarationString"]))
        return [dict(r, record_index=n) for n, r in enumerate(ordered)]

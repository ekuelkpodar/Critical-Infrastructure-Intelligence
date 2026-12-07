"""EPA Facility Registry Service: facility identities.

Written from EPA's FRS API page (see docs/source-review). NOT yet run live:
the documented host redirects to frs-public.epa.gov, which closed every
connection from the machine this was written on. So two things are
unconfirmed until a first live run:

* the JSON envelope. The page names the objects (an "FRS Facility" with
  RegistryId, FacilityName ... and optional ProgramFacilities) but not the
  wrapper around them. ``Results.FRSFacility`` is assumed; anything else is
  refused whole, never guessed at.
* whether the service caps the rows of one answer.

Scope is a deliberately small pilot: one request, facilities in one state
that report to the Toxics Release Inventory system (TRIS). It is a sample
for building and review, not the registry.

Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import json
import re
import urllib.parse

BASE = "https://ofmpub.epa.gov/frs_public2/frs_rest_services.get_facilities"
PILOT = (("state_abbr", "DE"), ("pgm_sys_acrnm", "TRIS"), ("program_output", "yes"), ("output", "JSON"))
MAX_FACILITIES = 5000
SIMPLE = ("RegistryId", "FacilityName", "LocationAddress", "SupplementalLocation", "CityName", "CountyName",
          "StateAbbr", "ZipCode", "FIPSCode", "Latitude83", "Longitude83")
PROGRAM = ("ProgramSystemAcronym", "ProgramSystemId", "ProgramFacilityName")
_REGISTRY_ID = re.compile(r"^\d{6,15}$")


def _text(value) -> str | None:
    """A simple value as text; None when the source left it out."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (str, int, float)):
        s = str(value).strip()
        return s or None
    return None


def _programs(value) -> list[dict]:
    if isinstance(value, dict):                       # {"ProgramFacility": [...]} or one program object
        value = value.get("ProgramFacility", value)
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        return []
    out = []
    for p in value:
        if not isinstance(p, dict):
            raise ValueError("FRS: a program facility is not an object")
        row = {k: _text(p.get(k)) for k in PROGRAM}
        if row["ProgramSystemAcronym"] and row["ProgramSystemId"]:
            out.append({k: v for k, v in row.items() if v is not None})
    return sorted(out, key=lambda r: (r["ProgramSystemAcronym"], r["ProgramSystemId"]))


class EpaFrsAdapter:
    source_id, name, version = "epa-frs", "epa_frs_facilities", "1"

    def requests(self, target) -> list[str]:
        if target.locator != "facility-registry":
            raise ValueError(f"epa-frs has no target {target.locator!r}")
        return [BASE + "?" + urllib.parse.urlencode(PILOT)]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        doc = json.loads(body)
        results = doc.get("Results") if isinstance(doc, dict) else None
        items = results.get("FRSFacility") if isinstance(results, dict) else None
        if isinstance(items, dict):
            items = [items]                           # a single facility may come as one object
        if not isinstance(items, list):
            raise ValueError("FRS: unexpected response envelope (expected Results.FRSFacility)")
        if len(items) > MAX_FACILITIES:
            raise ValueError(f"FRS: more than {MAX_FACILITIES} facilities in one answer; narrow the scope")
        out, seen = [], set()
        for n, item in enumerate(items):
            if not isinstance(item, dict):
                raise ValueError(f"FRS facility {n} is not an object")
            rid, name = _text(item.get("RegistryId")), _text(item.get("FacilityName"))
            if not rid or not _REGISTRY_ID.match(rid) or not name:
                raise ValueError(f"FRS facility {n} lacks a valid RegistryId or a FacilityName")
            if rid in seen:
                raise ValueError(f"FRS facility {n} repeats RegistryId {rid}")
            seen.add(rid)
            rec = {k: v for k in SIMPLE if (v := _text(item.get(k))) is not None}
            rec["programs"] = _programs(item.get("ProgramFacilities"))
            rec["record_index"] = n
            out.append(rec)
        return out

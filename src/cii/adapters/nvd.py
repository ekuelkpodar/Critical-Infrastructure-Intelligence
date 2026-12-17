"""NVD (NIST National Vulnerability Database): records for the CVEs in CISA's KEV catalog.

Written from NVD's developer pages (see docs/source-review). The CVE API 2.0
is asked only for the CVEs NVD marks as appearing in CISA's Known Exploited
Vulnerabilities catalog (the documented ``hasKev`` parameter), in pages of
the documented maximum of 2,000. That is a bounded pilot, not the database.

What NVD asks of users, and how it is met:

* "sleep" six seconds between requests: ``min_interval_seconds``;
* update "no more than once every two hours": ``min_refresh_seconds``;
* an optional key goes in the ``apiKey`` request header (``CII_NVD_KEY``);
* content attributed to NVD must not be modified: values are copied as
  given. Fields are selected, never rewritten.

Kept per CVE: identifiers and dates, NVD's status word, CVSS metrics,
weakness (CWE) identifiers and the vulnerable CPE match strings. Each match
string is also given with the part, vendor and product it spells out: pieces
of the string, cut out unchanged, so they can be counted. Left out on
purpose: descriptions and reference links. This is defensive reference
data; reference lists can point at exploit material, which the platform
does not hold.
"""
from __future__ import annotations

import json
import re

BASE = "https://services.nvd.nist.gov/rest/json/cves/2.0"
PAGE, PAGES = 2000, 2                      # the documented maximum page; two pages cover 4,000 CVEs
MAX_CPES = 100
_CVE = re.compile(r"^CVE-\d{4}-\d{4,}$")
_METRICS = ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2")


def _cvss(metrics) -> list[dict]:
    out = []
    for family in _METRICS:
        for m in (metrics or {}).get(family) or []:
            data = m.get("cvssData") or {}
            row = {"version": data.get("version"), "source": m.get("source"), "type": m.get("type"),
                   "baseScore": data.get("baseScore"),
                   "baseSeverity": data.get("baseSeverity", m.get("baseSeverity")),   # v2 keeps it one level up
                   "vectorString": data.get("vectorString")}
            if row["baseScore"] is None or not row["version"]:
                raise ValueError("NVD: a CVSS metric lacks a version or a base score")
            out.append({k: v for k, v in row.items() if v is not None})
    return out


def _cwes(weaknesses) -> list[dict]:
    out = []
    for w in weaknesses or []:
        for d in w.get("description") or []:
            if d.get("value"):
                row = {"source": w.get("source"), "type": w.get("type"), "cwe": d["value"]}
                out.append({k: v for k, v in row.items() if v is not None})
    return out


def _cpes(configurations) -> list[str]:
    found = set()
    for c in configurations or []:
        for node in c.get("nodes") or []:
            for match in node.get("cpeMatch") or []:
                if match.get("vulnerable") is True and isinstance(match.get("criteria"), str):
                    found.add(match["criteria"])
    return sorted(found)


_CPE_PARTS = ("a", "o", "h")              # application, operating system, hardware


def cpe_identifier(text: str) -> dict:
    """One NVD product identifier, with the part, vendor and product it spells out.

    A CPE 2.3 formatted string has thirteen colon-separated fields; a colon inside a value is written
    with a backslash. The three names are pieces of the string itself, cut out and not reworded. A string
    that is not exactly that shape is kept whole and nothing is cut from it.
    """
    fields, cur, i = [], "", 0
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text):
            cur += text[i:i + 2]
            i += 2
            continue
        if text[i] == ":":
            fields.append(cur)
            cur = ""
        else:
            cur += text[i]
        i += 1
    fields.append(cur)
    if fields[:2] != ["cpe", "2.3"] or len(fields) != 13 or "" in fields or fields[2] not in _CPE_PARTS:
        return {"criteria": text}
    part, vendor, product = fields[2:5]
    return {"criteria": text, "part": part, "vendor": vendor, "product": product,
            "vendor_and_product": f"{vendor}:{product}"}


class NvdAdapter:
    source_id, name, version = "nvd", "nvd_cves_in_kev", "2"
    key_env, key_required = "CII_NVD_KEY", False
    max_bytes = 120_000_000               # 2,000 full CVE records in one answer
    min_interval_seconds = 6              # NVD: "sleep" scripts for six seconds between requests
    min_refresh_seconds = 2 * 3600        # NVD: automated requests no more than once every two hours

    def requests(self, target) -> list[str]:
        if target.locator != "cves-2.0":
            raise ValueError(f"nvd has no target {target.locator!r}")
        return [f"{BASE}?hasKev&resultsPerPage={PAGE}&startIndex={PAGE * n}" for n in range(PAGES)]

    def headers(self, key: str) -> dict:
        return {"apiKey": key}

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        if len(bodies) != PAGES:
            raise ValueError("NVD: one response per page is expected")
        out, seen, total = [], set(), None
        for page, body in enumerate(bodies):
            doc = json.loads(body)
            items = doc.get("vulnerabilities") if isinstance(doc, dict) else None
            if not isinstance(items, list) or not isinstance(doc.get("totalResults"), int) \
                    or doc.get("startIndex") != PAGE * page:
                raise ValueError(f"NVD page {page}: unexpected response envelope")
            total = doc["totalResults"] if total is None else total
            for n, item in enumerate(items):
                cve = item.get("cve") if isinstance(item, dict) else None
                if not isinstance(cve, dict) or not _CVE.match(str(cve.get("id", ""))):
                    raise ValueError(f"NVD page {page} record {n} has no valid CVE id")
                if cve["id"] in seen:
                    raise ValueError(f"NVD page {page} record {n} repeats {cve['id']}")
                seen.add(cve["id"])
                rec = {k: cve[k] for k in ("id", "published", "lastModified", "vulnStatus", "sourceIdentifier")
                       if isinstance(cve.get(k), str) and cve[k]}
                cpes = _cpes(cve.get("configurations"))
                rec.update(cvss=_cvss(cve.get("metrics")), cwes=_cwes(cve.get("weaknesses")),
                           cpes=cpes[:MAX_CPES], cpe_names=[cpe_identifier(c) for c in cpes[:MAX_CPES]],
                           cpe_count=len(cpes), page=page, record_index=n,
                           source_total=total)
                out.append(rec)
        if total is None or len(out) < total:
            raise ValueError(f"NVD: {total} CVEs match but only {len(out)} were returned; add a page")
        return out

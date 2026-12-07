"""openFDA recall enforcement reports (drug, device, food).

Run live once on 2026-12-07 (three requests, no key). Written from openFDA's documented query form (see docs/source-review). Each
request is one bounded page of the most recently reported recalls; this is a
sample for cross-referencing, not a complete or current recall list. The
source says this data "should not be used as a method to collect data to
issue alerts to the public": nothing here may feed an alert.

Only the listed scalar fields are kept. The nested ``openfda`` object is
dropped whole, which also keeps licensed GMDN device terms out.
"""
from __future__ import annotations

import json
import urllib.parse

BASE = "https://api.fda.gov"
CATEGORIES = ("drug", "device", "food")
PAGE = 100
FIELDS = ("recall_number", "event_id", "status", "classification", "product_type", "recalling_firm",
          "city", "state", "country", "voluntary_mandated", "initial_firm_notification",
          "distribution_pattern", "product_description", "product_quantity", "reason_for_recall",
          "recall_initiation_date", "center_classification_date", "termination_date", "report_date",
          "code_info")
# The live source returns some records with an empty recall_number, so it is not required.
REQUIRED = ("event_id", "recalling_firm", "report_date")


def _signed(url: str, key: str) -> str:
    return url + ("&" if "?" in url else "?") + "api_key=" + urllib.parse.quote(key, safe="")


class OpenFdaEnforcementAdapter:
    source_id, name, version = "openfda", "openfda_enforcement", "1"
    key_env, key_required = "CII_OPENFDA_KEY", False  # without a key the source allows 1,000 requests a day

    def requests(self, target) -> list[str]:
        if target.locator != "enforcement":
            raise ValueError(f"openfda has no target {target.locator!r}")
        return [f"{BASE}/{c}/enforcement.json?sort=report_date:desc&limit={PAGE}" for c in CATEGORIES]

    signed = staticmethod(_signed)

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        if len(bodies) != len(CATEGORIES):
            raise ValueError("openFDA: one response per category is expected")
        out, seen = [], set()
        for category, body in zip(CATEGORIES, bodies):
            doc = json.loads(body)
            meta = doc.get("meta") if isinstance(doc, dict) else None
            items = doc.get("results") if isinstance(doc, dict) else None
            if not isinstance(meta, dict) or not isinstance(items, list) or len(items) > PAGE:
                raise ValueError(f"openFDA {category}: unexpected response envelope")
            total = (meta.get("results") or {}).get("total")
            for n, item in enumerate(items):
                if not isinstance(item, dict) or any(not isinstance(item.get(k), str) or not item[k] for k in REQUIRED):
                    raise ValueError(f"openFDA {category} record {n} lacks {', '.join(REQUIRED)}")
                number = item.get("recall_number")
                if number:
                    if (category, number) in seen:
                        raise ValueError(f"openFDA {category} record {n} repeats recall {number}")
                    seen.add((category, number))
                rec = {k: item[k] for k in FIELDS if isinstance(item.get(k), str) and item[k]}  # empty stays absent
                rec.update(category=category, record_index=n, source_last_updated=meta.get("last_updated"),
                           source_total=total if isinstance(total, int) else None)
                out.append(rec)
        return out

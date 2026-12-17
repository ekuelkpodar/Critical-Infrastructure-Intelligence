"""openFDA recall enforcement reports (drug, device, food).

Written from openFDA's documented query form (see docs/source-review). Three
requests, no key: for each category, every enforcement report FDA dated
inside one fixed window of three months. The window is small enough that a
category fits in one page of the documented maximum of 1,000; an answer
that says more reports match than it returns is refused whole, as is a
record dated outside the window. So what is held is every report of the
window as FDA had it on the day asked. It is not the recall list before or
after the window, and FDA revises reports. The source says this data
"should not be used as a method to collect data to issue alerts to the
public": nothing here may feed an alert.

Version 1 (run live 2026-12-07) read the 100 most recently reported records
of each category, which was a sample of nothing in particular.

Only the listed scalar fields are kept. The nested ``openfda`` object is
dropped whole, which also keeps licensed GMDN device terms out.
"""
from __future__ import annotations

import json
import urllib.parse

BASE = "https://api.fda.gov"
CATEGORIES = ("drug", "device", "food")
PAGE = 1000                                # the documented maximum for one request
WINDOW = ("20260901", "20261130")          # report dates, both ends included: three whole months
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
    source_id, name, version = "openfda", "openfda_enforcement", "2"
    max_bytes = 12_000_000
    min_interval_seconds = 1
    key_env, key_required = "CII_OPENFDA_KEY", False  # without a key the source allows 1,000 requests a day

    def requests(self, target) -> list[str]:
        if target.locator != "enforcement":
            raise ValueError(f"openfda has no target {target.locator!r}")
        return [f"{BASE}/{c}/enforcement.json?search=report_date:[{WINDOW[0]}+TO+{WINDOW[1]}]&sort=report_date:desc"
                f"&limit={PAGE}" for c in CATEGORIES]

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
            if isinstance(total, bool) or not isinstance(total, int) or total != len(items):
                # More reports match than one page returns (or the count is missing): a partial window is not held.
                raise ValueError(f"openFDA {category}: {len(items)} records returned, the source counts {total}; refused")
            for n, item in enumerate(items):
                if not isinstance(item, dict) or any(not isinstance(item.get(k), str) or not item[k] for k in REQUIRED):
                    raise ValueError(f"openFDA {category} record {n} lacks {', '.join(REQUIRED)}")
                if not WINDOW[0] <= item["report_date"] <= WINDOW[1]:
                    raise ValueError(f"openFDA {category} record {n} is dated {item['report_date']}, outside the window asked for")
                number = item.get("recall_number")
                if number:
                    if (category, number) in seen:
                        raise ValueError(f"openFDA {category} record {n} repeats recall {number}")
                    seen.add((category, number))
                rec = {k: item[k] for k in FIELDS if isinstance(item.get(k), str) and item[k]}  # empty stays absent
                rec.update(category=category, record_index=n, source_last_updated=meta.get("last_updated"),
                           source_total=total, window_from=WINDOW[0], window_to=WINDOW[1])
                out.append(rec)
        return out

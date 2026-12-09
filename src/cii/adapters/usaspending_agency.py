"""USAspending: one agency's obligation totals for one fiscal year, and its contract totals by industry.

Written from the API's endpoint list (https://api.usaspending.gov/docs/endpoints,
read 2026-12-09) and the answer each endpoint gave to one small request.
Three requests, all for the Department of Defense (toptier code 097):

  awards/                          the agency's obligations and transaction count
  obligations_by_award_category/   obligations by award category
  sub_agency/                      obligations, transactions and new awards by sub-agency

Every figure is a total over many awards. No request asks for an award or a
recipient, and no response read here carries one. The sub-agency response
also lists contracting offices under each sub-agency; they are dropped.

A second target asks for the Department's contract obligations by NAICS
industry code, for the whole country and the same fiscal year. That
endpoint (search/spending_by_category/naics/) answers only a JSON body, so
the requests are `Post`s: one per page of 100 codes. The response gives no
total count, so a fixed number of pages is asked for and the copy is
refused unless the last page says there are no more. Each row is a code,
its title and an amount; nothing in it names an award or a recipient.
A row the source gives with no code is not loaded: nothing identifies it.

The owner approved this source for category totals only, never a named
recipient. The site's Dun & Bradstreet limitation covers business names,
addresses and DUNS numbers, none of which is in these totals.
Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import json
import re

from ..collect import Post

AGENCY = "097"                            # Department of Defense
FISCAL_YEAR = 2025                        # the latest fiscal year that had ended when this was written
BASE = f"https://api.usaspending.gov/api/v2/agency/{AGENCY}/"
PAGE = 100
GROUPINGS = ("agency", "award_category", "sub_agency")       # in the order of the three requests

NAICS_URL = "https://api.usaspending.gov/api/v2/search/spending_by_category/naics/"
NAICS_PAGES = 15                          # room for 1,500 codes; the copy is refused if the source has more
NAICS_FILTERS = {"time_period": [{"start_date": f"{FISCAL_YEAR - 1}-10-01", "end_date": f"{FISCAL_YEAR}-09-30"}],
                 "agencies": [{"type": "awarding", "tier": "toptier", "name": "Department of Defense"}],
                 "award_type_codes": ["A", "B", "C", "D"]}
NAICS_SCOPE = (f"contracts (award types A, B, C and D) awarded by the Department of Defense, actions dated "
               f"{FISCAL_YEAR - 1}-10-01 to {FISCAL_YEAR}-09-30, all places")
_CODE = re.compile(r"^\d{2,6}$")


def _number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


class UsaspendingAgencyTotalsAdapter:
    source_id, name, version = "usaspending", "usaspending_agency_totals", "1"
    max_bytes = 2_000_000
    min_refresh_seconds = 24 * 3600

    def requests(self, target) -> list[str]:
        if target.locator == "industry-obligation-totals":
            return [Post(NAICS_URL, {"filters": NAICS_FILTERS, "category": "naics", "limit": PAGE, "page": n})
                    for n in range(1, NAICS_PAGES + 1)]
        if target.locator != "agency-obligation-totals":
            raise ValueError(f"usaspending has no adapter for target {target.locator!r}")
        year = f"?fiscal_year={FISCAL_YEAR}"
        return [BASE + "awards/" + year, BASE + "obligations_by_award_category/" + year,
                BASE + "sub_agency/" + year + f"&limit={PAGE}&page=1"]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        if target.locator == "industry-obligation-totals":
            return self._industries(bodies)
        try:
            awards, categories, subs = (json.loads(b) for b in bodies)
        except ValueError as e:
            raise ValueError("USAspending: three JSON responses were expected") from e
        if not all(isinstance(d, dict) for d in (awards, categories, subs)):
            raise ValueError("USAspending: a response is not a JSON object")
        ident = {"fiscal_year": FISCAL_YEAR, "toptier_code": AGENCY}
        for doc, what in ((awards, "awards"), (subs, "sub_agency")):
            if doc.get("toptier_code") != AGENCY or doc.get("fiscal_year") != FISCAL_YEAR:
                raise ValueError(f"USAspending {what}: the answer is not for the agency and year asked for")

        if not _number(awards.get("obligations")) or not _count(awards.get("transaction_count")):
            raise ValueError("USAspending awards: obligations or transaction count missing")
        agency = {"total_id": f"{FISCAL_YEAR}/{AGENCY}/agency", "grouping": "agency", **ident,
                  "obligations": awards["obligations"], "transaction_count": awards["transaction_count"]}
        if isinstance(awards.get("latest_action_date"), str) and awards["latest_action_date"]:
            agency["latest_action_date"] = awards["latest_action_date"]

        rows, total = categories.get("results"), categories.get("total_aggregated_amount")
        if not isinstance(rows, list) or not rows or not _number(total):
            raise ValueError("USAspending award categories: no results or no total")
        by_category = []
        for row in rows:
            name = row.get("category") if isinstance(row, dict) else None
            if not isinstance(name, str) or not name or not _number(row.get("aggregated_amount")):
                raise ValueError("USAspending award categories: a row has no category or no amount")
            by_category.append({"total_id": f"{FISCAL_YEAR}/{AGENCY}/award-category/{name}", "grouping": "award_category",
                                **ident, "category": name, "aggregated_amount": row["aggregated_amount"]})
        if abs(sum(r["aggregated_amount"] for r in by_category) - total) > 0.05:
            raise ValueError("USAspending award categories: the rows do not add up to the total given; refused")

        rows, meta = subs.get("results"), subs.get("page_metadata")
        if not isinstance(rows, list) or not isinstance(meta, dict):
            raise ValueError("USAspending sub-agencies: no results or no page information")
        if meta.get("hasNext") or meta.get("total") != len(rows):
            raise ValueError(f"USAspending sub-agencies: {meta.get('total')!r} counted, {len(rows)} carried; refused")
        by_sub = []
        for row in rows:
            name = row.get("name") if isinstance(row, dict) else None
            if (not isinstance(name, str) or not name.strip() or not _number(row.get("total_obligations"))
                    or not _count(row.get("transaction_count")) or not _count(row.get("new_award_count"))):
                raise ValueError("USAspending sub-agencies: a row has no name or lacks a figure")
            rec = {"total_id": f"{FISCAL_YEAR}/{AGENCY}/sub-agency/{name}", "grouping": "sub_agency", **ident,
                   "name": name, "total_obligations": row["total_obligations"],
                   "transaction_count": row["transaction_count"], "new_award_count": row["new_award_count"]}
            if isinstance(row.get("abbreviation"), str) and row["abbreviation"]:
                rec["abbreviation"] = row["abbreviation"]
            by_sub.append(rec)                   # row["children"], the offices, is dropped here
        by_category.sort(key=lambda r: r["category"])
        by_sub.sort(key=lambda r: r["name"])     # by name: the order carries no ranking
        out = [agency, *by_category, *by_sub]
        if len({r["total_id"] for r in out}) != len(out):
            raise ValueError("USAspending: two rows share a name")
        return [dict(r, record_index=n) for n, r in enumerate(out)]

    @staticmethod
    def _industries(bodies: list[bytes]) -> list[dict]:
        if len(bodies) != NAICS_PAGES:
            raise ValueError("USAspending industries: one response per page is expected")
        out, ended = {}, False
        for n, body in enumerate(bodies, start=1):
            doc = json.loads(body)
            rows = doc.get("results") if isinstance(doc, dict) else None
            meta = doc.get("page_metadata") if isinstance(doc, dict) else None
            if (not isinstance(rows, list) or not isinstance(meta, dict) or doc.get("category") != "naics"
                    or doc.get("spending_level") != "transactions" or meta.get("page") != n
                    or not isinstance(meta.get("hasNext"), bool) or len(rows) > PAGE):
                raise ValueError(f"USAspending industries: page {n} is not the answer that was asked for")
            if ended and rows:
                raise ValueError(f"USAspending industries: page {n} has rows after the source said there were no more")
            if meta["hasNext"] and len(rows) != PAGE:
                raise ValueError(f"USAspending industries: page {n} is short but says more follow")
            ended = ended or not meta["hasNext"]
            for row in rows:
                code = row.get("code") if isinstance(row, dict) else None
                if not _number(row.get("amount") if isinstance(row, dict) else None):
                    raise ValueError(f"USAspending industries: a row on page {n} has no amount")
                if code is not None and (not isinstance(code, str) or not _CODE.match(code)):
                    raise ValueError(f"USAspending industries: a row on page {n} has a code that is not a NAICS code")
                if code is None:
                    # The source gives a few amounts with no code and no title. Nothing identifies such a row,
                    # so it is not made into a total, and no code is made up for it. The raw copy keeps it.
                    continue
                if code in out:
                    raise ValueError(f"USAspending industries: {code} appears twice")
                rec = {"total_id": f"{FISCAL_YEAR}/{AGENCY}/naics/{code}", "grouping": "naics", "fiscal_year": FISCAL_YEAR,
                       "scope": NAICS_SCOPE, "code": code, "amount": row["amount"], "page": n}
                if isinstance(row.get("name"), str) and row["name"].strip():
                    rec["name"] = row["name"]
                out[code] = rec
        if not ended:
            raise ValueError(f"USAspending industries: more than {NAICS_PAGES} pages; refused, not cut short")
        ordered = sorted(out.values(), key=lambda r: r["total_id"])      # by code: the order carries no ranking
        return [dict(r, record_index=i) for i, r in enumerate(ordered)]

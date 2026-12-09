"""NRC: the List of Power Reactor Units.

Read from the NRC's own page
(https://www.nrc.gov/facilities-safety/operating-reactors/list-power-reactor-units,
read 2026-12-09): one table of "plant name, docket and license number,
reactor type, location, operator and NRC region". The NRC also offers a
spreadsheet of operating reactors, last updated in 2023; the page is
current and needs no spreadsheet reader, so the page is what is read.

One request. The table is found by the summary the NRC gives it and its
column headings are checked; a page whose table has changed is refused.
The page states no total, so the copy is "the list as the page showed it".

The location column reads like "6 miles WNW of Russellville, AR". Only the
state at its end is kept, and it is the named town's state, not necessarily
the unit's (a unit near a border may be measured from a town in the next
state). The distance, direction and town are dropped.

Use limit recorded by the owner: non-commercial research and internal use.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

URL = "https://www.nrc.gov/facilities-safety/operating-reactors/list-power-reactor-units"
SUMMARY = "List of Power Reactor Units"
HEADINGS = ("Plant Name Docket Number", "License Number", "Reactor Type", "Location", "Owner/Operator", "NRC Region")
_DOCKET = re.compile(r"^(.+?)\s+(05\d{6})$")
_STATE = re.compile(r",\s*([A-Z]{2})$")
_SPACE = re.compile(r"\s+")


class _Table(HTMLParser):
    """Collects the text of each cell of the one table carrying the NRC's summary."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.tables, self._in, self._cell = [], 0, False, None

    def handle_starttag(self, tag, attrs):
        if tag == "table" and dict(attrs).get("summary") == SUMMARY:
            self.tables += 1
            self._in = True
        elif self._in and tag == "tr":
            self.rows.append([])
        elif self._in and tag in ("td", "th"):
            self._cell = []
        elif self._cell is not None and tag == "br":
            self._cell.append(" ")

    def handle_endtag(self, tag):
        if tag == "table":
            self._in = False
        elif self._in and tag in ("td", "th") and self._cell is not None:
            self.rows[-1].append(_SPACE.sub(" ", "".join(self._cell).replace("\xa0", " ")).strip())
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


class NrcReactorListAdapter:
    source_id, name, version = "nrc-adams", "nrc_power_reactor_units", "1"
    max_bytes = 3_000_000
    min_refresh_seconds = 24 * 3600

    def requests(self, target) -> list[str]:
        if target.locator != "power-reactor-units":
            raise ValueError(f"nrc-adams has no adapter for target {target.locator!r}")
        return [URL]

    def normalize(self, target, bodies: list[bytes]) -> list[dict]:
        (body,) = bodies
        page = _Table()
        page.feed(body.decode("utf-8", errors="strict"))
        if page.tables != 1 or len(page.rows) < 2:
            raise ValueError("NRC: the page does not carry exactly one table with the expected summary and rows")
        if tuple(page.rows[0]) != HEADINGS:
            raise ValueError(f"NRC: the table's headings have changed: {page.rows[0]}")
        out = {}
        for n, cells in enumerate(page.rows[1:]):
            if len(cells) != len(HEADINGS) or not all(cells):
                raise ValueError(f"NRC row {n} does not have the six filled cells")
            unit, licence, kind, location, operator, region = cells
            named, state = _DOCKET.match(unit), _STATE.search(location)
            if not named or not state or not region.isdigit():
                raise ValueError(f"NRC row {n}: the docket, the state at the end of the location, or the region is not as expected")
            name, docket = named.groups()
            if docket in out:
                raise ValueError(f"NRC: docket {docket} appears twice")
            # The location's distance, direction and town are dropped here; only the state is kept.
            out[docket] = {"docket": docket, "plant_name": name, "license_number": licence, "reactor_type": kind,
                           "reference_state": state.group(1), "owner_operator": operator, "nrc_region": region}
        return [dict(out[k], record_index=n) for n, k in enumerate(sorted(out))]

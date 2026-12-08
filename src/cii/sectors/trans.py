"""Transportation Systems Intelligence module: public-use aviation facilities.

The Bureau of Transportation Statistics republishes the FAA's airport
facility records in its National Transportation Atlas Database. This module
records the inventory of public-use landing facilities: what kind of site
each is, who owns it by FAA's category, whether it is operational, and the
codes FAA records for its tower and for 14 CFR Part 139.

It is an inventory. A Part 139 code is what FAA's record shows; it is never
a statement here that a rule applies to an airport. Positions, runways,
services and contacts are not loaded, private-use sites are left out, and nothing ranks or compares facilities. Rail, road,
transit, maritime and pipeline have no data yet.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ..datasets import BOOKKEEPING
from ..modules import Analytic, DatasetBinding, Module, register

# column -> fact name. Codes are kept as FAA's codes.
FACTS = (
    ("ARPT_ID", "faa_location_id_as_reported"),
    ("ICAO_ID", "icao_id_as_reported"),
    ("SITE_TYPE_CODE", "site_type_code_as_reported"),
    ("OWNERSHIP_TYPE_CODE", "ownership_type_code_as_reported"),
    ("FACILITY_USE_CODE", "facility_use_code_as_reported"),
    ("ARPT_STATUS", "facility_status_code_as_reported"),
    ("FAR_139_TYPE_CODE", "part_139_type_code_as_reported"),
    ("FAR_139_CARRIER_SER_CODE", "part_139_carrier_service_code_as_reported"),
    ("NASP_CODE", "nasp_code_as_reported"),
    ("TWR_TYPE_CODE", "tower_type_code_as_reported"),
    ("ACTIVATION_DATE", "activation_date_as_reported"),
    ("CITY", "city_as_reported"),
    ("COUNTY_NAME", "county_as_reported"),
    ("STATE_CODE", "state_as_reported"),
    ("EFF_DATE", "faa_effective_date_as_reported"),
)


class AviationFacility(BaseModel):
    """One facility row as this module accepts it: FAA's site number and name, and codes that may be blank.

    Anything else in a record is refused, so a position or a telephone number cannot arrive by accident."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    SITE_NO: str = Field(pattern=r"^[0-9]{1,6}\.[0-9]{0,3}$")
    ARPT_NAME: str = Field(min_length=1)
    ARPT_ID: str | None = None
    ICAO_ID: str | None = None
    SITE_TYPE_CODE: str | None = None
    OWNERSHIP_TYPE_CODE: str | None = None
    FACILITY_USE_CODE: str | None = None
    ARPT_STATUS: str | None = None
    FAR_139_TYPE_CODE: str | None = None
    FAR_139_CARRIER_SER_CODE: str | None = None
    NASP_CODE: str | None = None
    TWR_TYPE_CODE: str | None = None
    ACTIVATION_DATE: str | None = None
    CITY: str | None = None
    COUNTY_NAME: str | None = None
    STATE_CODE: str | None = None
    EFF_DATE: str | None = None


def _subject(rec) -> tuple:
    # FAA's site number, exactly as written (it ends in a full stop for a site's first facility).
    return ("facility", "faa-site", rec["SITE_NO"], rec.get("ARPT_NAME", ""))


def _load(rec, mint, edge, fact) -> None:
    row = AviationFacility(**{k: v for k, v in rec.items() if k not in BOOKKEEPING}).model_dump(exclude_none=True)
    site = mint(*_subject(row))
    for column, name in FACTS:
        if row.get(column):                             # a blank in the source stays absent
            fact(site, name, row[column], {"SITE_NO": row["SITE_NO"], column: row[column]})


_PILOT = ("A pilot sample: public-use landing facilities of one state, as BTS republishes FAA's records. "
          "Private-use sites are not included. Codes are FAA's, copied. ")
_SRC = ("bts",)

MODULE = register(Module(
    module_id="trans", kind="sector", version="1", sector_ids=("trans",),
    summary="Public-use aviation facilities as BTS republishes FAA's records: site type, ownership category, "
            "status, tower type and Part 139 codes, as reported. No positions, runways, services or contacts.",
    schemas={"aviation_facility": AviationFacility},
    datasets=(DatasetBinding(
        source_id="bts", record_id=lambda rec: rec["SITE_NO"], subject=_subject, load=_load,
        date_field="", date_means="the source gives the FAA data cycle's effective date, not a date for a row",
        show=("ARPT_NAME", "ARPT_ID", "SITE_TYPE_CODE", "ARPT_STATUS"),
        not_compared=("EFF_DATE",), artifact_index=lambda rec: 1,   # rows are in the second response; the first is the count
        caveat=_PILOT + "This is an inventory. A Part 139 code is what FAA's record shows and does not say which "
               "rules apply to a facility. Positions, telephone numbers, services and inspection details are "
               "never read. Research use only.",
    ),),
    analytics=(
        Analytic("aviation-facilities-by-site-type", "Public-use aviation facilities counted by site type",
                 kind="facility", count_by="site_type_code_as_reported", sources=_SRC,
                 caveat=_PILOT + "A is an airport, H a heliport, S a seaplane base; other letters are FAA's."),
        Analytic("aviation-facilities-by-ownership-type", "Public-use aviation facilities counted by ownership type code",
                 kind="facility", count_by="ownership_type_code_as_reported", sources=_SRC,
                 caveat=_PILOT + "The code is FAA's ownership category, not a statement of who controls a facility."),
        Analytic("aviation-facilities-by-tower-type", "Public-use aviation facilities counted by tower type",
                 kind="facility", count_by="tower_type_code_as_reported", sources=_SRC,
                 caveat=_PILOT + "NON-ATCT means FAA records no air traffic control tower."),
        Analytic("aviation-facilities-by-part-139-code", "Public-use aviation facilities counted by Part 139 type code",
                 kind="facility", count_by="part_139_type_code_as_reported", sources=_SRC,
                 caveat=_PILOT + "A facility with no code is counted apart; that is FAA's record being blank, not a "
                        "finding that Part 139 does or does not apply."),
        Analytic("operational-public-use-airports", "Public-use airports FAA records as operational",
                 kind="facility", where=("site_type_code_as_reported=A", "facility_status_code_as_reported=O"),
                 sources=_SRC,
                 caveat=_PILOT + "Operational is FAA's status code O in the data cycle held. It does not say a "
                        "facility is open today."),
    ),
))

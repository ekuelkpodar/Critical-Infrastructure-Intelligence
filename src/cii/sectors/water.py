"""Water and Wastewater Intelligence module: the public water system inventory.

EPA's Safe Drinking Water Information System lists every public water
system with what its primacy agency (usually a state) reports about it: the
kind of system, who owns it, how many people it serves and where its water
comes from. This module records that inventory.

It is an inventory, not a compliance record. Violations, site visits and
enforcement are in the same file and are not loaded. Neither are the
administrative contact of a system (a person) or which system sells water
to which. Nothing here says a rule applies to a system or that its water is
or is not safe. Wastewater has no data yet.
"""
from __future__ import annotations

from ..modules import Analytic, DatasetBinding, Module, register
from ..ontology import Extension

# column -> fact name. Codes are kept as EPA's codes; EPA's own reference table says what each means.
FACTS = (
    ("PWS_TYPE_CODE", "pws_type_code_as_reported"),
    ("PWS_ACTIVITY_CODE", "pws_activity_code_as_reported"),
    ("OWNER_TYPE_CODE", "owner_type_code_as_reported"),
    ("POPULATION_SERVED_COUNT", "population_served_as_reported"),
    ("SERVICE_CONNECTIONS_COUNT", "service_connections_as_reported"),
    ("PRIMARY_SOURCE_CODE", "primary_source_code_as_reported"),
    ("GW_SW_CODE", "gw_sw_code_as_reported"),
    ("IS_WHOLESALER_IND", "is_wholesaler_as_reported"),
    ("IS_SCHOOL_OR_DAYCARE_IND", "is_school_or_daycare_as_reported"),
    ("PRIMACY_AGENCY_CODE", "primacy_agency_code_as_reported"),
    ("PRIMACY_TYPE", "primacy_type_as_reported"),
    ("EPA_REGION", "epa_region_as_reported"),
)


def _subject(rec) -> tuple:
    return ("water_system", "epa-pwsid", rec["PWSID"], rec.get("PWS_NAME", ""))


def _load(rec, mint, edge, fact) -> None:
    system = mint(*_subject(rec))
    ident = {"PWSID": rec["PWSID"], "SUBMISSIONYEARQUARTER": rec["SUBMISSIONYEARQUARTER"]}
    fact(system, "sdwis_snapshot_quarter", rec["SUBMISSIONYEARQUARTER"], ident)
    for column, name in FACTS:
        if rec.get(column):                             # a blank in the source stays absent
            fact(system, name, rec[column], {**ident, column: rec[column]})


_PILOT = ("A pilot sample: the systems of one primacy agency, in the newest quarterly snapshot in EPA's file. "
          "Figures are what the primacy agency reported; EPA calls the population an estimate. ")

MODULE = register(Module(
    module_id="water", kind="sector", version="1", sector_ids=("water",),
    summary="Public water systems as EPA's SDWIS inventory lists them: type, owner type, population served and "
            "water source, as reported. No violations, contacts or system-to-system links.",
    ontology=Extension(kinds=frozenset({"water_system"})),
    datasets=(DatasetBinding(
        source_id="epa-sdwis", record_id=lambda rec: rec["PWSID"], subject=_subject, load=_load,
        date_field="", date_means="the source gives a reporting quarter, not a date, for an inventory row",
        show=("PWS_NAME", "PWS_TYPE_CODE", "POPULATION_SERVED_COUNT", "PRIMARY_SOURCE_CODE"),
        not_compared=("SUBMISSIONYEARQUARTER",),
        caveat=_PILOT + "This is an inventory. It says nothing about water quality, violations or whether any "
               "rule applies to a system. Administrative contacts in the file are never read. Research use only.",
    ),),
    analytics=(
        Analytic("systems-by-type", "Public water systems counted by system type", kind="water_system",
                 count_by="pws_type_code_as_reported", sources=("epa-sdwis",),
                 caveat=_PILOT + "CWS is a community system, NTNCWS non-transient non-community, TNCWS transient "
                        "non-community."),
        Analytic("systems-by-primary-source", "Public water systems counted by primary water source",
                 kind="water_system", count_by="primary_source_code_as_reported", sources=("epa-sdwis",),
                 caveat=_PILOT + "GW ground water, SW surface water, GU ground water under the influence of surface "
                        "water; a P after the code means purchased. A system with no code is counted apart."),
        Analytic("systems-by-owner-type", "Public water systems counted by owner type code", kind="water_system",
                 count_by="owner_type_code_as_reported", sources=("epa-sdwis",),
                 caveat=_PILOT + "The code is EPA's single-letter ownership category, copied."),
        Analytic("active-community-systems", "Active community water systems", kind="water_system",
                 where=("pws_type_code_as_reported=CWS", "pws_activity_code_as_reported=A"), sources=("epa-sdwis",),
                 caveat=_PILOT + "Active means the activity code the agency reported is A. Being listed says "
                        "nothing about compliance."),
        Analytic("community-systems-serving-10000-or-more",
                 "Community water systems reported as serving 10,000 people or more", kind="water_system",
                 where=("pws_type_code_as_reported=CWS", "population_served_as_reported>=10000"),
                 sources=("epa-sdwis",),
                 caveat=_PILOT + "A system with no population reported is left out, which does not make it small."),
    ),
))

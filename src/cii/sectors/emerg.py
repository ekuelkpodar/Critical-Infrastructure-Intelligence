"""Emergency Services Intelligence module: federal disaster declarations.

FEMA's Disaster Declarations Summaries list every federal declaration:
what kind it was, the incident type FEMA gave it, its dates, the areas
designated and which assistance programs were declared. This module records
them for a pilot state.

A declaration is a federal decision that assistance is available. It is not
a measure of harm, a count of incidents or a forecast, and an area without
one was not thereby unaffected. Nothing here describes a fire, police or
medical service, a dispatch system or any responder: no such data is held.
Assistance registrations and claims, which concern people, are never read.
"""
from __future__ import annotations

from ..modules import Analytic, DatasetBinding, Module, register
from ..ontology import Extension

FACTS = (
    ("declarationType", "declaration_type_as_reported"),
    ("incidentType", "incident_type_as_reported"),
    ("declarationTitle", "declaration_title_as_reported"),
    ("declarationDate", "declaration_date_as_reported"),
    ("fyDeclared", "fiscal_year_declared_as_reported"),
    ("incidentBeginDate", "incident_begin_date_as_reported"),
    ("incidentEndDate", "incident_end_date_as_reported"),
    ("ihProgramDeclared", "individuals_and_households_program_declared_as_reported"),
    ("iaProgramDeclared", "individual_assistance_program_declared_as_reported"),
    ("paProgramDeclared", "public_assistance_program_declared_as_reported"),
    ("hmProgramDeclared", "hazard_mitigation_program_declared_as_reported"),
    ("tribalRequest", "tribal_request_as_reported"),
    ("designatedIncidentTypes", "designated_incident_type_codes_as_reported"),
    ("state", "state_as_reported"),
    ("region", "fema_region_as_reported"),
)


def _subject(rec) -> tuple:
    return ("disaster_declaration", "fema-declaration", rec["femaDeclarationString"], rec.get("declarationTitle", ""))


def _load(rec, mint, edge, fact) -> None:
    decl = mint(*_subject(rec))
    ident = {"femaDeclarationString": rec["femaDeclarationString"]}
    for column, name in FACTS:
        if column in rec:                               # false is FEMA's answer and is kept; a blank stays absent
            fact(decl, name, rec[column], {**ident, column: rec[column]})
    # Each area as FEMA gives it: county code, place code and name.
    fact(decl, "designated_areas_as_reported", rec["designatedAreas"], {**ident, "designatedAreas": rec["designatedAreas"]})


_PILOT = ("A pilot sample: the federal declarations FEMA lists for one state. A declaration is a decision that "
          "federal assistance is available; it is not a measure of harm, and a year or place without one was not "
          "thereby unaffected. For statistical research only. ")
_SRC = ("fema",)

MODULE = register(Module(
    module_id="emerg", kind="sector", version="1", sector_ids=("emerg",),
    summary="Federal disaster declarations as FEMA lists them: type, incident type, dates, designated areas and "
            "programs declared, as reported. No responder, service or person is described.",
    ontology=Extension(kinds=frozenset({"disaster_declaration"})),
    datasets=(DatasetBinding(
        source_id="fema", record_id=lambda rec: rec["femaDeclarationString"], subject=_subject, load=_load,
        date_field="declarationDate", date_means="the date FEMA gives for the declaration",
        date_of=lambda rec: (rec.get("declarationDate") or "")[:10] or None,
        show=("declarationType", "incidentType", "declarationTitle", "fyDeclared"),
        locator="disaster-declarations",
        caveat=_PILOT + "FEMA cannot vouch for the data or analyses after retrieval. Not to be used to identify "
               "any individual or to decide anything about a person. Research use only.",
    ),),
    analytics=(
        Analytic("declarations-by-incident-type", "Declarations counted by the incident type FEMA gives",
                 kind="disaster_declaration", count_by="incident_type_as_reported", sources=_SRC,
                 caveat=_PILOT + "The type is FEMA's primary one; a declaration may cover several."),
        Analytic("declarations-by-declaration-type", "Declarations counted by declaration type",
                 kind="disaster_declaration", count_by="declaration_type_as_reported", sources=_SRC,
                 caveat=_PILOT + "DR is a major disaster declaration, EM an emergency declaration, FM a fire "
                        "management assistance declaration."),
        Analytic("declarations-by-fiscal-year", "Declarations counted by the fiscal year declared",
                 kind="disaster_declaration", count_by="fiscal_year_declared_as_reported", sources=_SRC,
                 caveat=_PILOT + "A count per year is not a trend in hazards: what is declared also depends on "
                        "law, policy and requests."),
        Analytic("declarations-with-public-assistance", "Declarations for which FEMA records the Public Assistance program",
                 kind="disaster_declaration", where=("public_assistance_program_declared_as_reported=True",),
                 sources=_SRC,
                 caveat=_PILOT + "The flag is FEMA's. It does not say what was paid or to whom."),
        Analytic("major-disaster-declarations", "Major disaster declarations",
                 kind="disaster_declaration", where=("declaration_type_as_reported=DR",), sources=_SRC,
                 caveat=_PILOT + "Listed, never ranked."),
    ),
))

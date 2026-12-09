"""Chemical Intelligence module (the reference sector module).

Facility records -> entities and candidate assertions.

`FacilityRecord` is the normalized shape a dataset adapter must emit. Loading
one creates entities and *candidate* edges and facts, each citing the raw
artifact it came from. Nothing is reviewed on load, and no link to a legal
provision is created: relevance to a rule is a person's judgement.
"""
from __future__ import annotations

import re

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .. import graph
from ..modules import Analytic, DatasetBinding, Module, register
from ..planner import canonical_json
from ..store import EvidenceStore


class _R(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExternalId(_R):
    namespace: str = Field(min_length=1)   # e.g. epa-frs, cas, osha-activity
    value: str = Field(min_length=1)


class ChemicalHolding(_R):
    chemical: ExternalId                   # CAS number where the source gives one
    name: str = ""
    process: str = Field(min_length=1)     # the source's own process label
    max_quantity_lbs: float | None = None  # None = not reported


class EnforcementRecord(_R):
    id: ExternalId
    # What the source says happened. The three are different things and stay different.
    stage: Literal["inspection", "allegation", "finding", "final_action"]
    date: str | None = None
    outcome: str | None = None             # for final_action: the disposition as the source words it


class ReleaseRecord(_R):
    id: ExternalId
    date: str | None = None
    chemical: ExternalId | None = None


class FacilityRecord(_R):
    facility: ExternalId
    name: str = ""
    state: str | None = None               # two-letter code as given by the source
    operator: ExternalId | None = None
    operator_name: str = ""
    holdings: tuple[ChemicalHolding, ...] = ()
    permits: tuple[ExternalId, ...] = ()
    enforcement: tuple[EnforcementRecord, ...] = ()
    releases: tuple[ReleaseRecord, ...] = ()
    suppliers: tuple[ExternalId, ...] = ()


def load_facility_records(store: EvidenceStore, records: list[dict], *, source_id: str, artifact_id: str,
                          observed_at: str, created_by: str, method: str) -> dict:
    """Validate records and write entities plus candidate assertions. Idempotent."""
    parsed = [FacilityRecord.model_validate(r) for r in records]  # all or nothing
    made: set[str] = set()
    entities: set[str] = set()

    def mint(kind, xid: ExternalId, label=""):
        eid = store.mint_entity(kind, xid.namespace, xid.value, label)
        entities.add(eid)
        return eid

    for i, rec in enumerate(parsed):
        def prov(fragment, valid_from=None):
            # Structured evidence: the exact fragment of the record, and where it sits in the artifact.
            return dict(source_id=source_id, artifact_id=artifact_id, observed_at=observed_at,
                        jurisdiction="US", method=method, created_by=created_by, valid_from=valid_from,
                        evidence=canonical_json({"record_index": i, "fragment": fragment}))

        def edge(s, p, o, fragment, valid_from=None):
            made.add(graph.propose_edge(store, s, p, o, **prov(fragment, valid_from)))

        fac = mint("facility", rec.facility, rec.name)
        if rec.state:
            edge(fac, "LOCATED_IN", graph.ref("jurisdiction", f"US-{rec.state.upper()}"), {"state": rec.state})
        if rec.operator:
            org = mint("organization", rec.operator, rec.operator_name)
            edge(org, "OPERATES", fac, {"operator": rec.operator.model_dump()})
        for h in rec.holdings:
            frag = h.model_dump()
            proc = mint("process", ExternalId(namespace=f"{rec.facility.namespace}-process",
                                              value=f"{rec.facility.value}/{h.process}"), h.process)
            chem = mint("chemical", h.chemical, h.name)
            edge(fac, "HAS_PROCESS", proc, frag)
            edge(proc, "HANDLES", chem, frag)
            if h.max_quantity_lbs is not None:
                made.add(graph.propose_fact(store, proc, "max_quantity_lbs", h.max_quantity_lbs, **prov(frag)))
        for p in rec.permits:
            edge(fac, "HOLDS_PERMIT", mint("permit", p), {"permit": p.model_dump()})
        for e in rec.enforcement:
            frag = e.model_dump()
            if e.stage == "inspection":
                edge(fac, "INSPECTED_BY", mint("inspection", e.id), frag, e.date)
            elif e.stage == "finding":
                edge(fac, "FOUND_IN", mint("inspection", e.id), frag, e.date)
            else:
                action = mint("enforcement_action", e.id)
                edge(fac, "NAMED_IN", action, {"id": e.id.model_dump()})
                if e.stage == "allegation":
                    edge(fac, "ALLEGED_IN", action, frag, e.date)
                else:  # final_action: the outcome attaches to the action, not to the facility as a finding
                    edge(action, "DISPOSED_AS", graph.ref("literal", e.outcome or "unspecified"), frag, e.date)
        for r in rec.releases:
            frag = r.model_dump()
            edge(fac, "HAD_INCIDENT", mint("incident", r.id), frag, r.date)
        for s in rec.suppliers:
            edge(mint("organization", s), "SUPPLIES", fac, {"supplier": s.model_dump()})
    return {"records": len(parsed), "entities": len(entities), "assertions": len(made),
            "status": "candidate", "note": "Nothing loaded here is reviewed."}


def _frs_subject(rec) -> tuple:
    return ("facility", "epa-frs", rec["RegistryId"], rec["FacilityName"])


def _frs_load(rec, mint, edge, fact) -> None:
    """One FRS facility. Identity only: FRS says where a facility is and which EPA programs know it."""
    fac = mint(*_frs_subject(rec))
    ident = {"RegistryId": rec["RegistryId"]}
    if rec.get("StateAbbr"):
        edge(fac, "LOCATED_IN", graph.ref("jurisdiction", f"US-{rec['StateAbbr'].upper()}"),
             {**ident, "StateAbbr": rec["StateAbbr"]})
    for key, name in (("LocationAddress", "street_address_as_reported"), ("CityName", "city_as_reported"),
                      ("CountyName", "county_as_reported"), ("ZipCode", "zip_code_as_reported")):
        if rec.get(key):
            fact(fac, name, rec[key], {**ident, key: rec[key]})
    if rec.get("Latitude") and rec.get("Longitude"):
        # The file names no datum, so none is claimed here.
        fact(fac, "coordinates_as_reported", {"latitude": rec["Latitude"], "longitude": rec["Longitude"]},
             {**ident, "Latitude": rec["Latitude"], "Longitude": rec["Longitude"]})
    for p in rec.get("programs", ()):
        # An identifier in another EPA system. Saying the two records are the same facility is an
        # identity judgement (SAME_AS), which only a person may make; this records the listing only.
        fact(fac, "listed_under_program_id", {"program": p["ProgramSystemAcronym"], "id": p["ProgramSystemId"]},
             {**ident, **p})
    for field, name in (("naics", "naics_code_as_listed"), ("sic", "sic_code_as_listed")):
        for c in rec.get(field, ()):
            # What a program system lists for the facility. A code describes an industry; it does not
            # say what the facility handles or that any rule applies to it.
            fact(fac, name, dict(c), {**ident, field: dict(c)})


ECHO_FACTS = (
    ("FAC_ACTIVE_FLAG", "echo_any_permit_active_as_reported"),
    ("FAC_INSPECTION_COUNT", "echo_inspections_last_5_years_as_reported"),
    ("FAC_DATE_LAST_INSPECTION", "echo_date_of_last_inspection_as_reported"),
    ("FAC_INFORMAL_COUNT", "echo_informal_enforcement_actions_last_5_years_as_reported"),
    ("FAC_DATE_LAST_INFORMAL_ACTION", "echo_date_of_last_informal_action_as_reported"),
    ("FAC_FORMAL_ACTION_COUNT", "echo_formal_enforcement_actions_last_5_years_as_reported"),
    ("FAC_DATE_LAST_FORMAL_ACTION", "echo_date_of_last_formal_action_as_reported"),
    ("FAC_PENALTY_COUNT", "echo_penalties_last_5_years_as_reported"),
    ("FAC_TOTAL_PENALTIES", "echo_total_penalties_usd_as_reported"),
    ("FAC_QTRS_WITH_NC", "echo_quarters_in_noncompliance_of_last_12_as_reported"),
    ("FAC_COMPLIANCE_STATUS", "echo_compliance_status_as_reported"),
)


def _echo_subject(rec) -> tuple:
    # ECHO identifies a facility by its FRS registry id, so this is the FRS entity, not a second one.
    return ("facility", "epa-frs", rec["REGISTRY_ID"], rec["FAC_NAME"])


def _echo_load(rec, mint, edge, fact) -> None:
    """EPA's summary figures for one facility, as facts that say what EPA's file says.

    Nothing here is an edge: no enforcement stage, permit or incident is asserted, because a
    summary count does not identify one. Every value is the source's own text, "as reported".
    """
    fac = mint(*_echo_subject(rec))
    for column, name in ECHO_FACTS:
        if rec.get(column):
            fact(fac, name, rec[column], {"REGISTRY_ID": rec["REGISTRY_ID"], column: rec[column]})


_US_DATE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")


def us_date(value) -> str | None:
    """MM/DD/YYYY, the form EPA's ECHO files use (checked on the file fetched 2026-12-08), as YYYY-MM-DD."""
    m = _US_DATE.match(value or "")
    return f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m and 1 <= int(m.group(1)) <= 12 else None


CASE_FACTS = (
    ("ACTIVITY_TYPE_DESC", "case_type_as_reported"),
    ("ACTIVITY_STATUS_DESC", "case_status_as_reported"),
    ("ACTIVITY_STATUS_DATE", "case_status_date_as_reported"),
    ("LEAD", "case_lead_agency_as_reported"),
    ("FISCAL_YEAR", "case_fiscal_year_as_reported"),
    ("TOTAL_PENALTY_ASSESSED_AMT", "case_total_penalty_assessed_usd_as_reported"),
    ("VOLUNTARY_SELF_DISCLOSURE_FLAG", "case_voluntary_self_disclosure_as_reported"),
)
CASE_LISTS = (("milestones", "case_milestone_as_reported", "ACTUAL_DATE"),
              ("law_sections", "case_law_section_cited_as_reported", None),
              ("conclusions", "case_conclusion_as_reported", "SETTLEMENT_ENTERED_DATE"))


def _case_subject(rec) -> tuple:
    # Labelled by its number only: a case name can be a person's name, and is not read.
    return ("enforcement_action", "epa-icis-case", rec["CASE_NUMBER"], "")


def _case_load(rec, mint, edge, fact) -> None:
    """One federal enforcement case, in EPA's words and at EPA's stages.

    A facility is NAMED_IN the case, which says nothing about fault or outcome. Whether anything
    was alleged or found against it is not asserted: the file does not say it per facility. The
    outcome EPA records attaches to the case, never to a facility.
    """
    case = mint(*_case_subject(rec))
    ident = {"CASE_NUMBER": rec["CASE_NUMBER"]}
    for f in rec["facilities"]:
        fac = mint("facility", "epa-frs", f["REGISTRY_ID"], f.get("FACILITY_NAME", ""))
        edge(fac, "NAMED_IN", case, {**ident, "facilities": dict(f)})
    for column, name in CASE_FACTS:
        if rec.get(column):
            fact(case, name, rec[column], {**ident, column: rec[column]})
    for field, name, date_column in CASE_LISTS:
        for item in rec.get(field, ()):
            fact(case, name, dict(item), {**ident, field: dict(item)},
                 us_date(item.get(date_column)) if date_column else None)
    if rec.get("ENF_OUTCOME_DESC"):
        edge(case, "DISPOSED_AS", graph.ref("literal", rec["ENF_OUTCOME_DESC"]),
             {**ident, "ENF_OUTCOME_DESC": rec["ENF_OUTCOME_DESC"]})


# The chemical sector needs no vocabulary of its own yet: facilities, processes, chemicals,
# permits, inspections and incidents are shared by every industrial sector, so they are core.
# FRS is the one EPA source with a confirmed download. Water and critical manufacturing name the
# same target; the binding lives here until a second sector needs a different scope.
MODULE = register(Module(
    module_id="chem", kind="sector", version="1", sector_ids=("chem",),
    summary="Chemical facilities, processes, holdings, permits, enforcement stages, releases and suppliers.",
    schemas={"facility_record": FacilityRecord},
    datasets=(DatasetBinding(
        source_id="epa-frs", record_id=lambda rec: rec["RegistryId"], subject=_frs_subject, load=_frs_load,
        date_field="", date_means="the source gives no date for a facility record",
        show=("FacilityName", "CityName", "StateAbbr"),
        caveat="A small pilot sample (one state, facilities the TRI system links to) of a file EPA says is "
               "not the complete registry. "
               "A facility listed here is identified and carries the industry codes EPA program systems list "
               "for it, nothing more: it says nothing about what the facility handles or whether any rule "
               "applies to it. Research use only.",
    ), DatasetBinding(
        source_id="epa-echo", record_id=lambda rec: rec["REGISTRY_ID"], subject=_echo_subject, load=_echo_load,
        date_field="", date_means="the source gives no date for a facility summary",
        show=("FAC_NAME", "FAC_COMPLIANCE_STATUS", "FAC_INSPECTION_COUNT", "FAC_FORMAL_ACTION_COUNT"),
        caveat="A small pilot sample (one state, facilities EPA flags as having a TRI ID). These are EPA's own "
               "summary figures at the time of the file. An enforcement action or a status word is what EPA's "
               "systems record; it is not a finding by this platform and not a determination that a violation "
               "occurred. EPA says data quality before November 2000 is unknown and that larger facilities are "
               "recorded more completely. Research use only.",
    ), DatasetBinding(
        source_id="epa-echo", locator="enforcement-cases", record_id=lambda rec: rec["CASE_NUMBER"],
        subject=_case_subject, load=_case_load,
        date_field="ACTIVITY_STATUS_DATE", date_of=lambda rec: us_date(rec.get("ACTIVITY_STATUS_DATE")),
        date_means="the date of the case's current status, as EPA records it",
        show=("ACTIVITY_TYPE_DESC", "ACTIVITY_STATUS_DESC", "ENF_OUTCOME_DESC"),
        caveat="A pilot sample: federal (EPA-led) cases that name a facility in one state. State-led cases are "
               "not in this file. A case naming a facility is not a finding that the facility violated "
               "anything; cases are withdrawn, combined and closed without action, and the outcome is EPA's own "
               "wording for the case as a whole. Case names, defendants and summaries are not read. EPA says "
               "cases entered before 1996 may lack settlement detail. Research use only.",
    )),
    analytics=(
        Analytic("facilities-by-industry-code", "Facilities counted by the NAICS codes EPA program systems list for them",
                 kind="facility", count_by="naics_code_as_listed.code", sources=("epa-frs",),
                 caveat="A pilot sample of one state. A facility can carry several codes from several programs, so "
                        "counts add up to more than the facilities. A code is a label a program system holds; it "
                        "does not say what the facility handles or that any rule applies."),
        Analytic("facilities-by-compliance-status", "Facilities counted by the compliance status word EPA records",
                 kind="facility", count_by="echo_compliance_status_as_reported", sources=("epa-echo",),
                 caveat="A pilot sample. The status is EPA's own summary word at the time of the file, not a "
                        "finding by this platform and not a determination that a violation occurred. Facilities "
                        "with nothing recorded are counted apart, not as compliant."),
        Analytic("chemical-manufacturing-with-violation-status",
                 "Facilities listed under NAICS 325 whose EPA status word contains 'Violation'",
                 kind="facility", where=("naics_code_as_listed.code^=325", "echo_compliance_status_as_reported~=Violation"),
                 sources=("epa-frs", "epa-echo"),
                 caveat="A pilot sample joining two EPA files on EPA's own registry id. The status word is EPA's "
                        "summary, which includes 'No Violation Identified'; read each one. Not a determination."),
        Analytic("cases-by-statute", "Federal enforcement cases counted by the statute of the law sections cited",
                 kind="enforcement_action", count_by="case_law_section_cited_as_reported.STATUTE_CODE",
                 sources=("epa-echo",),
                 caveat="EPA-led cases naming a facility in the pilot state. A citation is what the case cites, "
                        "not a finding. A case citing two statutes is counted under both."),
        Analytic("cases-by-outcome", "Federal enforcement cases counted by EPA's recorded outcome",
                 kind="enforcement_action", follow=("DISPOSED_AS",), count_by="related", sources=("epa-echo",),
                 caveat="Only cases with an outcome on record are counted; a case without one is undecided or "
                        "unrecorded, not dismissed. Outcomes include cases EPA did not pursue."),
    ),
))

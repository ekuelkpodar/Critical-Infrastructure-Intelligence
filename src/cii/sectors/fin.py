"""Financial Services Intelligence module: FDIC-insured institutions.

Records what the FDIC's BankFind data says about each insured institution
in the pilot: its class, charter and primary federal regulator, when it was
established and insured, whether it is open, its reported assets, deposits
and offices, and the holding company the Federal Reserve assigns as its
regulatory top holder.

These are reported figures for a stated report date. Nothing here is a
rating, a judgement of soundness, or investment advice, and a regulator
code says who supervises an institution, not which rules apply to it.
"""
from __future__ import annotations

from ..modules import Analytic, DatasetBinding, Module, register
from ..ontology import Extension

# field -> fact name. Codes stay the FDIC's codes; amounts stay in thousands of dollars as reported.
FACTS = (
    ("ACTIVE", "fdic_active_flag_as_reported"),
    ("BKCLASS", "institution_class_code_as_reported"),
    ("REGAGNT", "primary_federal_regulator_code_as_reported"),
    ("CHRTAGNT", "chartering_agency_code_as_reported"),
    ("CHARTER", "occ_charter_number_as_reported"),
    ("ESTYMD", "established_date_as_reported"),
    ("INSDATE", "deposit_insurance_date_as_reported"),
    ("ENDEFYMD", "end_date_as_reported"),
    ("CITY", "main_office_city_as_reported"),
    ("STALP", "main_office_state_as_reported"),
    ("OFFICES", "offices_as_reported"),
    ("SPECGRPN", "specialization_group_as_reported"),
    ("CB", "community_bank_flag_as_reported"),
    ("FED_RSSD", "federal_reserve_id_as_reported"),
    ("DATEUPDT", "fdic_last_update_as_reported"),
)
AMOUNTS = (("ASSET", "total_assets_thousand_usd_as_reported"), ("DEP", "total_deposits_thousand_usd_as_reported"))


def _subject(rec) -> tuple:
    return ("organization", "fdic-cert", rec["CERT"], rec.get("NAME", ""))


def _holder(rec) -> bool:
    return str(rec.get("RSSDHCR") or "").strip() not in ("", "0")       # the FDIC writes 0 where there is none


def _load(rec, mint, edge, fact) -> None:
    bank = mint(*_subject(rec))
    ident = {"CERT": rec["CERT"]}
    for field, name in FACTS:
        if field in rec:
            fact(bank, name, rec[field], {**ident, field: rec[field]})
    for field, name in AMOUNTS:
        if field in rec:                                # an amount means nothing without its report date
            fact(bank, name, {"value": rec[field], "report_date": rec.get("REPDTE")},
                 {**ident, field: rec[field], "REPDTE": rec.get("REPDTE")})
    if _holder(rec):
        holder = mint("organization", "fed-rssd", str(rec["RSSDHCR"]).strip(), str(rec.get("NAMEHCR") or ""))
        edge(bank, "HELD_BY", holder, {**ident, "RSSDHCR": rec["RSSDHCR"]})


# Holding companies are organizations too; this keeps a count to entities with an FDIC record of their own.
_LISTED = "fdic_active_flag_as_reported>=0"
_PILOT = ("A pilot sample: institutions whose main office is in one state, open and closed, as the FDIC's API "
          "listed them on the day of the fetch. ")
_NOT_ADVICE = "Reported figures only: not a rating, not a view on soundness and not investment advice."

MODULE = register(Module(
    module_id="fin", kind="sector", version="1", sector_ids=("fin",),
    summary="FDIC-insured institutions: class, charter, primary regulator, status, reported assets and deposits, "
            "and regulatory top holder, as the FDIC lists them.",
    ontology=Extension(
        # The regulatory top holder the Federal Reserve assigns, as the FDIC repeats it. Not a statement of ownership share.
        predicates={"HELD_BY": ({"organization"}, {"organization"})},
    ),
    datasets=(DatasetBinding(
        source_id="fdic-bankfind", record_id=lambda rec: rec["CERT"], subject=_subject, load=_load,
        date_field="", date_means="the source gives a last-update stamp, kept as a fact, not a record date",
        show=("NAME", "ACTIVE", "BKCLASS", "REGAGNT", "ASSET", "DEP", "REPDTE"),
        caveat=_PILOT + "Amounts are in thousands of dollars for the report date shown. A regulator code says who "
               "supervises an institution; it does not say which rules apply to it. For a closed institution the "
               "figures and the holder are those of its last report. " + _NOT_ADVICE
               + " Research use only.",
    ),),
    analytics=(
        Analytic("institutions-by-class", "Institutions counted by FDIC institution class", kind="organization",
                 where=(_LISTED,), count_by="institution_class_code_as_reported", sources=("fdic-bankfind",),
                 caveat=_PILOT + "The code is the FDIC's class code, copied. " + _NOT_ADVICE),
        Analytic("institutions-by-primary-regulator", "Institutions counted by primary federal regulator",
                 kind="organization", where=(_LISTED,), count_by="primary_federal_regulator_code_as_reported", sources=("fdic-bankfind",),
                 caveat=_PILOT + "Who supervises, as the FDIC records it; never which rules apply. " + _NOT_ADVICE),
        Analytic("active-institutions-by-specialization", "Open institutions counted by the FDIC's specialization group",
                 kind="organization", where=("fdic_active_flag_as_reported=1",),
                 count_by="specialization_group_as_reported", sources=("fdic-bankfind",),
                 caveat=_PILOT + "The group is the FDIC's label for asset concentration. " + _NOT_ADVICE),
        Analytic("active-institutions-by-top-holder", "Open institutions counted by regulatory top holder",
                 kind="organization", where=("fdic_active_flag_as_reported=1",), follow=("HELD_BY",),
                 count_by="related", sources=("fdic-bankfind",),
                 caveat=_PILOT + "Only institutions with a top holder on record are counted. The holder is the one "
                        "the Federal Reserve assigns for regulation, not a statement of ownership share. " + _NOT_ADVICE),
        Analytic("active-institutions-reporting-10bn-assets-or-more",
                 "Open institutions reporting total assets of $10 billion or more", kind="organization",
                 where=("fdic_active_flag_as_reported=1", "total_assets_thousand_usd_as_reported.value>=10000000"),
                 sources=("fdic-bankfind",),
                 caveat=_PILOT + "Assets are as reported for each institution's own report date, in thousands of "
                        "dollars. An institution with no figure is left out, which does not make it small. " + _NOT_ADVICE),
    ),
))

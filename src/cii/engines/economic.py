"""Economic engine: industry statistics from the Census Bureau and spending totals from USAspending.

County Business Patterns counts business establishments with paid
employees by industry and place, with employment and payroll. This engine
records one cell per year, state and industry, as published.

A cell is a statistic about an industry in a place. It names no business,
and the Bureau's terms forbid using its data to identify one, so a cell is
never linked to a facility or an organization. Employment and payroll carry
the Bureau's noise flag beside them; a figure the Bureau marks not available
is absent here, never zero. Nothing is estimated, ranked or forecast.

USAspending gives an agency's obligations for a fiscal year in total, by
award category and by sub-agency. This engine records each total as given.
A total covers many awards. It names no recipient, and no award or
recipient is ever read. The same holds for the Department of Defense's
contract totals by NAICS industry code, which are national.
"""
from __future__ import annotations

from ..modules import DatasetBinding, Module, register
from ..ontology import Extension

FIGURES = (
    ("EMP", "EMP_NF", "employment_mid_march_as_reported", "employment_noise_flag_as_reported"),
    ("QP1", "QP1_NF", "first_quarter_payroll_thousand_usd_as_reported", "first_quarter_payroll_noise_flag_as_reported"),
    ("AP", "AP_NF", "annual_payroll_thousand_usd_as_reported", "annual_payroll_noise_flag_as_reported"),
)


def cell_id(rec) -> str:
    return f"{rec['YEAR']}/{rec['FIPSTATE']}/{rec['NAICS']}"


def _subject(rec) -> tuple:
    return ("industry_statistic", "census-cbp", cell_id(rec),
            f"NAICS {rec['NAICS']}, state FIPS {rec['FIPSTATE']}, {rec['YEAR']}")


def _load(rec, mint, edge, fact) -> None:
    cell = mint(*_subject(rec))
    ident = {"YEAR": rec["YEAR"], "FIPSTATE": rec["FIPSTATE"], "NAICS": rec["NAICS"]}
    fact(cell, "data_year", rec["YEAR"], ident)
    fact(cell, "state_fips_as_reported", rec["FIPSTATE"], ident)
    fact(cell, "naics_code_as_reported", rec["NAICS"], ident)
    fact(cell, "establishments_as_reported", rec["EST"], {**ident, "EST": rec["EST"]})
    for value, flag, value_name, flag_name in FIGURES:
        fact(cell, flag_name, rec[flag], {**ident, flag: rec[flag]})
        if value in rec:                                # dropped by the adapter when the flag is N
            fact(cell, value_name, rec[value], {**ident, value: rec[value], flag: rec[flag]})


def total_id(rec) -> str:
    return rec["total_id"]


def _total_subject(rec) -> tuple:
    what = {"agency": "whole agency", "award_category": f"award category {rec.get('category')}",
            "sub_agency": rec.get("name")}[rec["grouping"]]
    return ("spending_total", "usaspending", total_id(rec),
            f"Agency {rec['toptier_code']}, fiscal year {rec['fiscal_year']}: {what}")


# Per grouping: the source's field for the amount, then (field, fact name) for everything else it gives.
_TOTAL_FIELDS = {
    "agency": ("obligations", (("transaction_count", "transaction_count_as_reported"),
                               ("latest_action_date", "latest_action_date_as_reported"))),
    "award_category": ("aggregated_amount", (("category", "award_category_as_reported"),)),
    "sub_agency": ("total_obligations", (("name", "sub_agency_name_as_reported"),
                                         ("abbreviation", "sub_agency_abbreviation_as_reported"),
                                         ("transaction_count", "transaction_count_as_reported"),
                                         ("new_award_count", "new_award_count_as_reported"))),
}


def _load_total(rec, mint, edge, fact) -> None:
    total = mint(*_total_subject(rec))
    ident = {"total_id": rec["total_id"]}
    fact(total, "grouping", rec["grouping"], {**ident, "grouping": rec["grouping"]})
    fact(total, "fiscal_year", rec["fiscal_year"], {**ident, "fiscal_year": rec["fiscal_year"]})
    fact(total, "agency_toptier_code_as_reported", rec["toptier_code"], {**ident, "toptier_code": rec["toptier_code"]})
    amount, others = _TOTAL_FIELDS[rec["grouping"]]
    fact(total, "obligated_amount_as_reported", rec[amount], {**ident, amount: rec[amount]})   # 0.0 is kept: the source says zero
    for column, name in others:
        if column in rec:
            fact(total, name, rec[column], {**ident, column: rec[column]})


def _load_industry_total(rec, mint, edge, fact) -> None:
    total = mint("spending_total", "usaspending", rec["total_id"],
                 f"Defense contracts, fiscal year {rec['fiscal_year']}: NAICS {rec['code']}")
    ident = {"total_id": rec["total_id"]}
    fact(total, "grouping", rec["grouping"], {**ident, "grouping": rec["grouping"]})
    fact(total, "fiscal_year", rec["fiscal_year"], {**ident, "fiscal_year": rec["fiscal_year"]})
    fact(total, "request_scope", rec["scope"], {**ident, "scope": rec["scope"]})        # what was asked for; ours, not the source's
    fact(total, "obligated_amount_as_reported", rec["amount"], {**ident, "amount": rec["amount"]})
    for column, name in (("code", "naics_code_as_reported"), ("name", "naics_title_as_reported")):
        if column in rec:
            fact(total, name, rec[column], {**ident, column: rec[column]})


MODULE = register(Module(
    module_id="economic", kind="engine", version="1",
    summary="Industry statistics from Census County Business Patterns (establishments, employment and payroll by "
            "state and NAICS industry, with the Bureau's noise flags) and USAspending obligation totals for one "
            "agency and fiscal year. Names no business and no award recipient.",
    ontology=Extension(kinds=frozenset({"industry_statistic", "spending_total"})),
    datasets=(DatasetBinding(
        source_id="census-cbp", record_id=cell_id, subject=_subject, load=_load,
        date_field="", date_means="a cell belongs to a data year; employment is for the week of March 12 of that year",
        show=("NAICS", "EST", "EMP", "EMP_NF"),
        caveat="A pilot sample: one state, one year, industries at the total, two-digit and three-digit levels. "
               "Employment and payroll include the Bureau's noise; the flag beside each says how much. A figure "
               "flagged N is not available and is absent, never zero. Statistics describe an industry in a place "
               "and must not be used to identify any business. Research use only.",
    ), DatasetBinding(
        source_id="usaspending", record_id=total_id, subject=_total_subject, load=_load_total,
        date_field="", date_means="a total belongs to a fiscal year (October to September)",
        show=("grouping", "category", "name", "aggregated_amount", "total_obligations"),
        artifact_index=lambda rec: ("agency", "award_category", "sub_agency").index(rec["grouping"]),
        caveat="Obligation totals for the Department of Defense (agency code 097) and one fiscal year, as "
               "USAspending gave them on the day read: for the agency, by award category and by sub-agency. "
               "An obligation is a commitment to pay, not a payment. A total covers many awards and names no "
               "recipient; no award or recipient is ever read, and no contracting office is kept. Totals are "
               "listed, never ranked. The site presents amounts in US dollars; figures change as agencies "
               "report and correct. Category totals only, by the owner's decision. Research use only.",
    ), DatasetBinding(
        source_id="usaspending", locator="industry-obligation-totals", record_id=total_id,
        subject=lambda rec: ("spending_total", "usaspending", rec["total_id"], rec.get("name", "")),
        load=_load_industry_total,
        date_field="", date_means="a total covers actions dated within one fiscal year (October to September)",
        show=("code", "name", "amount"), artifact_index=lambda rec: rec["page"] - 1,
        caveat="Department of Defense contract obligations by NAICS industry code, for the whole country and one "
               "fiscal year, as USAspending gave them on the day read. The source calls the figure \"amount\"; "
               "it is the obligations on contract actions in the period, a commitment to pay and not a payment, "
               "and it can be negative. The code is the one recorded on each contract, which describes the "
               "purchase, not everything the seller does. Amounts the source gives with no code are not loaded, so the "
               "codes held do not cover every contract. A total names no recipient and no award or recipient "
               "is ever read; a small total may rest on few awards and must not be used to work out who "
               "received them. Totals are listed, never ranked. It need not add up to the agency's contracts "
               "total, which is counted differently. Category totals only, by the owner's decision. Research "
               "use only.",
    )),
))

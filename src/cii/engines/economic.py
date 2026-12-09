"""Economic engine: industry statistics the Census Bureau publishes.

County Business Patterns counts business establishments with paid
employees by industry and place, with employment and payroll. This engine
records one cell per year, state and industry, as published.

A cell is a statistic about an industry in a place. It names no business,
and the Bureau's terms forbid using its data to identify one, so a cell is
never linked to a facility or an organization. Employment and payroll carry
the Bureau's noise flag beside them; a figure the Bureau marks not available
is absent here, never zero. Nothing is estimated, ranked or forecast.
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


MODULE = register(Module(
    module_id="economic", kind="engine", version="1",
    summary="Industry statistics from Census County Business Patterns: establishments, employment and payroll by "
            "state and NAICS industry, with the Bureau's noise flags. Names no business.",
    ontology=Extension(kinds=frozenset({"industry_statistic"})),
    datasets=(DatasetBinding(
        source_id="census-cbp", record_id=cell_id, subject=_subject, load=_load,
        date_field="", date_means="a cell belongs to a data year; employment is for the week of March 12 of that year",
        show=("NAICS", "EST", "EMP", "EMP_NF"),
        caveat="A pilot sample: one state, one year, industries at the total, two-digit and three-digit levels. "
               "Employment and payroll include the Bureau's noise; the flag beside each says how much. A figure "
               "flagged N is not available and is absent, never zero. Statistics describe an industry in a place "
               "and must not be used to identify any business. Research use only.",
    ),),
))

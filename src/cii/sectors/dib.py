"""Defense Industrial Base Intelligence module: Department of Defense obligation totals.

The sector is the industry that supplies the military. The only data this
module can ask about is what the Department of Defense obligated in a
fiscal year, in total, by award category and by sub-agency, as the economic
engine holds it from USAspending.

That describes the buyer. It says nothing about any contractor, supplier,
program, product or site: no award and no recipient is ever read. Reading
the "contracts" and "idvs" award categories as purchases from industry is
this module's own reading, for finding totals; it is not a definition by
CISA, the Department or USAspending. Nothing is ranked.

The module binds no source.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from ..modules import Analytic, Module, register

DEFENSE = "097"                                         # the Department of Defense's toptier agency code


class AwardCategoryReading(BaseModel):
    """How this module reads one of USAspending's award categories. The reading is the module's own."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    category: str
    read_as: Literal["purchase from industry", "assistance or other"]


READINGS = (
    AwardCategoryReading(category="contracts", read_as="purchase from industry"),
    AwardCategoryReading(category="idvs", read_as="purchase from industry"),
    AwardCategoryReading(category="grants", read_as="assistance or other"),
    AwardCategoryReading(category="direct_payments", read_as="assistance or other"),
    AwardCategoryReading(category="loans", read_as="assistance or other"),
    AwardCategoryReading(category="other", read_as="assistance or other"),
)

_SRC = ("usaspending",)
_AGENCY = f"agency_toptier_code_as_reported={DEFENSE}"
_READ = ("Department of Defense obligation totals as held from USAspending for one fiscal year. They describe what "
         "the Department committed to pay, not what it paid, and say nothing about any contractor, supplier, "
         "program or site: no award and no recipient is read. Totals are listed, never ranked; the order of a "
         "list carries no meaning. ")

MODULE = register(Module(
    module_id="dib", kind="sector", version="1", sector_ids=("dib",),
    summary="Department of Defense obligation totals (agency, award category, sub-agency) looked up in the "
            "economic engine's USAspending totals. Describes the buyer only; names no contractor. Binds no source.",
    schemas={"award_category_reading": AwardCategoryReading},
    consumes=_SRC,
    analytics=(
        Analytic("defense-agency-total", "The Department of Defense's obligations and transaction count for the year",
                 kind="spending_total", where=(_AGENCY, "grouping=agency"), sources=_SRC,
                 caveat=_READ + "All award categories together, assistance included."),
        Analytic("defense-obligations-by-award-category", "Department of Defense obligations by award category",
                 kind="spending_total", where=(_AGENCY, "grouping=award_category"), sources=_SRC,
                 caveat=_READ + "A category with an amount of zero is the source's zero, kept as given."),
        *(Analytic(f"defense-{r.category}-obligations",
                   f"Department of Defense obligations in the award category \"{r.category}\"",
                   kind="spending_total",
                   where=(_AGENCY, "grouping=award_category", f"award_category_as_reported={r.category}"), sources=_SRC,
                   caveat=_READ + "Reading this category as purchases from industry is this module's own, not a "
                          "definition by CISA, the Department or USAspending. It is not the size of the sector.")
          for r in READINGS if r.read_as == "purchase from industry"),
        Analytic("defense-obligations-by-sub-agency", "Department of Defense obligations by sub-agency",
                 kind="spending_total", where=(_AGENCY, "grouping=sub_agency"), sources=_SRC,
                 caveat=_READ + "Sub-agencies are parts of the Department (the buyers). The contracting offices "
                        "the source lists under them are not kept."),
    ),
))

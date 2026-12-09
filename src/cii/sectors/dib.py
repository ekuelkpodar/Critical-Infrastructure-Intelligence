"""Defense Industrial Base Intelligence module: Department of Defense obligation totals.

The sector is the industry that supplies the military. The only data this
module can ask about is what the Department of Defense obligated in a
fiscal year, in total, by award category and by sub-agency, and its
contract obligations by NAICS industry code for the whole country, as the
economic engine holds them from USAspending.

That describes the buyer and the kinds of thing it buys. It says nothing
about any contractor, supplier, program, product or site: no award and no
recipient is ever read. An industry total is the code recorded on
contracts; it is not a list of the sector's industries and not a measure
of any industry's dependence on the Department. Reading
the "contracts" and "idvs" award categories as purchases from industry is
this module's own reading, for finding totals; it is not a definition by
CISA, the Department or USAspending. Nothing is ranked.

The module binds no source.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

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


class IndustryGroup(BaseModel):
    """A group of NAICS codes this module lists together, by the digits the codes begin with."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    slug: str
    label: str
    naics_prefix: str = Field(pattern=r"^\d{1,3}$")


GROUPS = (
    IndustryGroup(slug="manufacturing", label="manufacturing (NAICS 31-33)", naics_prefix="3"),
    IndustryGroup(slug="professional-and-technical-services",
                  label="professional, scientific and technical services (NAICS 54)", naics_prefix="54"),
    IndustryGroup(slug="construction", label="construction (NAICS 23)", naics_prefix="23"),
    IndustryGroup(slug="information", label="information (NAICS 51)", naics_prefix="51"),
)

_SRC = ("usaspending",)
_AGENCY = f"agency_toptier_code_as_reported={DEFENSE}"
_INDUSTRY = ("Department of Defense contract obligations by NAICS industry code, national, one fiscal year, as held "
             "from USAspending. A commitment to pay, not a payment. The code is the one recorded on each contract. "
             "The totals say nothing about any contractor: no award and no recipient is read, and a small total must "
             "not be used to work out who received it. Listed, never ranked; the order of a list carries no meaning "
             "and nothing is added up here. Which codes are listed together is this module's own choice, not a "
             "definition of the sector by CISA, the Department or USAspending. ")
_READ = ("Department of Defense obligation totals as held from USAspending for one fiscal year. They describe what "
         "the Department committed to pay, not what it paid, and say nothing about any contractor, supplier, "
         "program or site: no award and no recipient is read. Totals are listed, never ranked; the order of a "
         "list carries no meaning. ")

MODULE = register(Module(
    module_id="dib", kind="sector", version="1", sector_ids=("dib",),
    summary="Department of Defense obligation totals (agency, award category, sub-agency, and contracts by NAICS "
            "industry code) looked up in the economic engine's USAspending totals. Names no contractor. Binds no "
            "source.",
    schemas={"award_category_reading": AwardCategoryReading, "industry_group": IndustryGroup},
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
        Analytic("defense-contract-totals-by-industry", "Department of Defense contract obligations by industry code",
                 kind="spending_total", where=("grouping=naics",), sources=_SRC,
                 caveat=_INDUSTRY + "Every code the source gave a total for."),
        *(Analytic(f"defense-contract-totals-{g.slug}",
                   f"Department of Defense contract obligations by industry code: {g.label}",
                   kind="spending_total", where=("grouping=naics", f"naics_code_as_reported^={g.naics_prefix}"),
                   sources=_SRC, caveat=_INDUSTRY + f"Codes beginning with {g.naics_prefix}.")
          for g in GROUPS),
    ),
))

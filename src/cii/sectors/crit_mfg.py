"""Critical Manufacturing Intelligence module: the sector's industries in the economic engine's statistics.

CISA describes the sector as four industries: primary metals, machinery,
electrical equipment, and transportation equipment. This module reads them
as NAICS subsectors 331, 333, 335 and 336. That reading is this module's,
for finding statistics; it is not a classification by CISA or the Census
Bureau, and it says nothing about whether any business belongs to the
sector or any rule applies to it.

The module binds no source. It asks its questions of County Business
Patterns cells the economic engine holds: counts by industry, never a
named manufacturer or site.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ..modules import Analytic, Module, register


class SectorIndustry(BaseModel):
    """One industry this module reads as part of the sector, and the NAICS subsector it is looked up under."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    slug: str
    cisa_term: str
    naics_subsector: str = Field(pattern=r"^\d{3}$")

    @property
    def cbp_code(self) -> str:                          # how County Business Patterns writes a three-digit code
        return self.naics_subsector + "///"


INDUSTRIES = (
    SectorIndustry(slug="primary-metals", cisa_term="primary metals manufacturing", naics_subsector="331"),
    SectorIndustry(slug="machinery", cisa_term="machinery manufacturing", naics_subsector="333"),
    SectorIndustry(slug="electrical-equipment", cisa_term="electrical equipment, appliance and component manufacturing",
                   naics_subsector="335"),
    SectorIndustry(slug="transportation-equipment", cisa_term="transportation equipment manufacturing",
                   naics_subsector="336"),
)

_SRC = ("census-cbp",)
_READ = ("County Business Patterns cells as held: a pilot of one state and one year. Counts by industry; no business "
         "is named and none may be identified from them. Reading the sector as NAICS 331, 333, 335 and 336 is this "
         "module's own, not CISA's or the Bureau's. ")

MODULE = register(Module(
    module_id="crit-mfg", kind="sector", version="1", sector_ids=("crit-mfg",),
    summary="The sector's four industries (primary metals, machinery, electrical equipment, transportation "
            "equipment) looked up in the economic engine's industry statistics. Binds no source.",
    schemas={"sector_industry": SectorIndustry},
    consumes=_SRC,
    analytics=(
        *(Analytic(f"{i.slug}-statistics", f"Statistics held for {i.cisa_term} (NAICS {i.naics_subsector})",
                   kind="industry_statistic", where=(f"naics_code_as_reported={i.cbp_code}",), sources=_SRC,
                   caveat=_READ + "Open the cell for establishments, employment and payroll with their noise flags.")
          for i in INDUSTRIES),
        Analytic("manufacturing-subsectors-by-employment-noise-flag",
                 "Manufacturing subsectors counted by the noise flag on their employment figure",
                 kind="industry_statistic", where=("naics_code_as_reported^=3", "naics_code_as_reported~=///"),
                 count_by="employment_noise_flag_as_reported", sources=_SRC,
                 caveat=_READ + "All of NAICS 31-33 at the three-digit level, not only the sector's four. G, H and "
                        "J are low, medium and high noise; N means the Bureau gives no employment figure, which "
                        "is not zero employment."),
    ),
))

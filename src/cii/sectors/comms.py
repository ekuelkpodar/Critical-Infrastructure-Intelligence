"""Communications Intelligence module: the sector's industries in the economic engine's statistics.

CISA describes the sector by five kinds of network: wireline, wireless,
satellite, cable and broadcast. County Business Patterns, at the levels
held, does not separate them. Wireline, wireless, satellite and cable
carriers are all inside one group, telecommunications; broadcasters are in
another. This module looks both up, and the information sector they sit in.

So a figure is about the industry group, never about a network, a carrier
or the sector's facilities. An establishment is a place of business with
paid employees: an office or a store counts, a tower or a cable does not.
The reading is this module's; it is not a classification by CISA, the FCC
or the Census Bureau, and it says nothing about whether any business
belongs to the sector or any rule applies to it.

The module binds no source and names no carrier, licensee, station or site.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ..modules import Analytic, Module, register


class IndustryGroup(BaseModel):
    """An industry group this module reads for one or more of CISA's network kinds, and the code it is held under."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    slug: str
    cisa_terms: tuple[str, ...] = Field(min_length=1)
    group: str                                           # the industry group's name, in plain words
    cbp_code: str = Field(pattern=r"^(?:\d{2}----|\d{3}///)$")   # as County Business Patterns writes it
    broader_because: str                                 # what else the group holds


GROUPS = (
    IndustryGroup(slug="telecommunications", cisa_terms=("wireline", "wireless", "satellite", "cable"),
                  group="telecommunications (NAICS 517)", cbp_code="517///",
                  broader_because="wireline, wireless, satellite and cable carriers together with resellers; the "
                                  "kinds of network cannot be told apart at this level"),
    IndustryGroup(slug="broadcasting", cisa_terms=("broadcast",),
                  group="broadcasting, except internet (NAICS 515)", cbp_code="515///",
                  broader_because="radio and television stations together with cable and subscription programming "
                                  "networks, which make programs rather than carry them"),
    IndustryGroup(slug="information-sector", cisa_terms=("communications as a whole",),
                  group="information (NAICS 51)", cbp_code="51----",
                  broader_because="publishing, software, motion pictures, data processing and libraries as well as "
                                  "telecommunications and broadcasting, so most of it is outside the sector"),
)

_SRC = ("census-cbp",)
_READ = ("County Business Patterns cells as held: a pilot of one state and one year. Counts by industry group; no "
         "business is named and none may be identified from them. An establishment is a place of business with "
         "paid employees, not a tower, cable or station. Matching CISA's network kinds to these groups is this "
         "module's own reading, not CISA's or the Bureau's. ")

MODULE = register(Module(
    module_id="comms", kind="sector", version="1", sector_ids=("comms",),
    summary="The industry groups nearest the sector's networks (telecommunications, broadcasting, and the "
            "information sector around them) looked up in the economic engine's statistics. Binds no source.",
    schemas={"industry_group": IndustryGroup},
    consumes=_SRC,
    analytics=tuple(
        Analytic(f"{g.slug}-statistics", f"Statistics held for {g.group}, read for {' / '.join(g.cisa_terms)}",
                 kind="industry_statistic", where=(f"naics_code_as_reported={g.cbp_code}",), sources=_SRC,
                 caveat=_READ + f"This group is broader than the sector: it holds {g.broader_because}. Open the "
                        "cell for establishments, employment and payroll with their noise flags.")
        for g in GROUPS),
))

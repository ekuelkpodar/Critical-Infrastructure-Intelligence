"""Commercial Facilities Intelligence module: the sector's industries in the economic engine's statistics.

CISA describes the sector by subsectors such as retail, lodging, real
estate, gaming, public assembly, sports leagues, outdoor events, and
entertainment and media. This module looks them up under the nearest
industry group County Business Patterns publishes at the levels held.

Every group here is broader than CISA's term. Retail trade is all retail,
not shopping centers. "Amusement, gambling and recreation" holds casinos
together with golf courses and gyms. So a figure is about the industry
group, never about the sector's facilities. The reading is this module's;
it is not a classification by CISA or the Census Bureau, and it says
nothing about whether any business belongs to the sector or any rule
applies to it.

The module binds no source and names no venue, hotel, store or owner.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ..modules import Analytic, Module, register


class IndustryGroup(BaseModel):
    """An industry group this module reads for one or more of CISA's subsectors, and the code it is held under."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    slug: str
    cisa_terms: tuple[str, ...] = Field(min_length=1)
    group: str                                           # the industry group's name, in plain words
    cbp_code: str = Field(pattern=r"^(?:\d{2}----|\d{3}///)$")   # as County Business Patterns writes it
    broader_because: str                                 # what else the group holds


GROUPS = (
    IndustryGroup(slug="retail-trade", cisa_terms=("retail",), group="retail trade (NAICS 44-45)", cbp_code="44----",
                  broader_because="all retail, including stores outside any shopping center and sellers with no store"),
    IndustryGroup(slug="accommodation", cisa_terms=("lodging",), group="accommodation (NAICS 721)", cbp_code="721///",
                  broader_because="hotels together with campgrounds and rooming houses"),
    IndustryGroup(slug="real-estate", cisa_terms=("real estate",), group="real estate (NAICS 531)", cbp_code="531///",
                  broader_because="lessors, agents and managers of every kind of property, homes included"),
    IndustryGroup(slug="performing-arts-and-spectator-sports",
                  cisa_terms=("public assembly", "sports leagues", "outdoor events"),
                  group="performing arts, spectator sports and related industries (NAICS 711)", cbp_code="711///",
                  broader_because="teams, promoters, agents and independent artists, not venues as such"),
    IndustryGroup(slug="amusement-gambling-and-recreation", cisa_terms=("gaming",),
                  group="amusement, gambling and recreation (NAICS 713)", cbp_code="713///",
                  broader_because="casinos together with amusement parks, golf courses, marinas and fitness centers"),
    IndustryGroup(slug="motion-picture-and-sound-recording", cisa_terms=("entertainment and media",),
                  group="motion picture and sound recording (NAICS 512)", cbp_code="512///",
                  broader_because="production and distribution as well as cinemas; broadcasting is not in it"),
)

_SRC = ("census-cbp",)
_READ = ("County Business Patterns cells as held: a pilot of one state and one year. Counts by industry group; no "
         "business is named and none may be identified from them. Matching CISA's subsectors to these groups is "
         "this module's own reading, not CISA's or the Bureau's. ")

MODULE = register(Module(
    module_id="comm-fac", kind="sector", version="1", sector_ids=("comm-fac",),
    summary="The industry groups nearest the sector's subsectors (retail, lodging, real estate, assembly and "
            "sports, gaming, entertainment) looked up in the economic engine's statistics. Binds no source.",
    schemas={"industry_group": IndustryGroup},
    consumes=_SRC,
    analytics=tuple(
        Analytic(f"{g.slug}-statistics", f"Statistics held for {g.group}, read for {' / '.join(g.cisa_terms)}",
                 kind="industry_statistic", where=(f"naics_code_as_reported={g.cbp_code}",), sources=_SRC,
                 caveat=_READ + f"This group is broader than the sector: it holds {g.broader_because}. Open the "
                        "cell for establishments, employment and payroll with their noise flags.")
        for g in GROUPS),
))

"""Communications Intelligence module: industry statistics, and the FCC's 2021 fixed broadband coverage counts.

The module has two parts. The first, below, reads the economic engine's
industry statistics. The second binds one FCC table: for the nation and
each state, as of June 2021, the population with no fixed broadband
provider, one, two, or three or more, by speed, by urban or rural and by
tribal or not. Those are the FCC's figures, copied; nothing is added up or
compared here. They come from provider filings that counted a whole census
block as served when any part of it could be, so they overstate coverage.
Rows for counties, places and other small areas are never requested. A
figure describes people in a category; it says nothing about any place,
provider, network or outage.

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

The module names no carrier, licensee, station or site.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ..modules import Analytic, DatasetBinding, Module, register
from ..ontology import Extension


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

FACTS = (
    ("as_of", "data_as_of_as_reported"),
    ("type", "area_type_as_reported"),
    ("id", "area_id_as_reported"),
    ("tech", "technology_code_as_reported"),
    ("urban_rural", "urban_rural_as_reported"),
    ("tribal_non", "tribal_non_as_reported"),
    ("speed", "speed_as_reported"),
    ("has_0", "population_with_0_providers_as_reported"),
    ("has_1", "population_with_1_provider_as_reported"),
    ("has_2", "population_with_2_providers_as_reported"),
    ("has_3more", "population_with_3_or_more_providers_as_reported"),
)


def _subject(rec) -> tuple:
    return ("coverage_count", "fcc-area-2021", rec["coverage_id"],
            f"FCC fixed broadband, June 2021: {rec['type']} {rec['id']}, technologies {rec['tech']}, "
            f"{rec['urban_rural']}/{rec['tribal_non']}, speed {rec['speed']}")


def _load(rec, mint, edge, fact) -> None:
    cell = mint(*_subject(rec))
    for column, name in FACTS:
        if column in rec:
            fact(cell, name, rec[column], {"coverage_id": rec["coverage_id"], column: rec[column]})


_FCC = ("fcc-opendata",)
_COVER = ("The FCC's fixed broadband area table as of June 2021, national and state rows only: the population with no "
          "provider, one, two, or three or more. The figures are old; the FCC points to a newer map this project "
          "cannot read. They rest on provider filings that counted a whole census block as served if any part of it "
          "could be, so they overstate coverage. A figure describes people in a category, not a place: no county, "
          "town, provider or network is requested or held, and nothing here says where service is weak or depends "
          "on one company. Figures are listed as the FCC gives them; nothing is added up, compared or ranked. ")
_CODES = ("Codes are the FCC's, read as: technology letters a ADSL, c cable, f fiber, o other, s satellite, w fixed "
          "wireless; U urban, R rural; T tribal, N not tribal; speed is the least download speed in megabits per "
          "second. That reading is this module's and is not in the table itself. ")

MODULE = register(Module(
    module_id="comms", kind="sector", version="1", sector_ids=("comms",),
    summary="The industry groups nearest the sector's networks (telecommunications, broadcasting, and the "
            "information sector around them) looked up in the economic engine's statistics; and the FCC's June "
            "2021 counts of population by number of fixed broadband providers, for the nation and states only.",
    ontology=Extension(kinds=frozenset({"coverage_count"})),
    datasets=(DatasetBinding(
        source_id="fcc-opendata", record_id=lambda rec: rec["coverage_id"], subject=_subject, load=_load,
        date_field="", date_means="every row is as of June 2021, by the portal's own note; the table was last "
                                  "changed in 2022",
        show=("type", "id", "tech", "urban_rural", "tribal_non", "speed", "has_0", "has_1", "has_2", "has_3more"),
        caveat=_COVER + _CODES + "A population figure the table leaves blank is absent, not zero. National and "
               "state rows only, by the owner's decision. Research use only.",
    ),),
    schemas={"industry_group": IndustryGroup},
    consumes=_SRC,
    analytics=tuple(
        Analytic(f"{g.slug}-statistics", f"Statistics held for {g.group}, read for {' / '.join(g.cisa_terms)}",
                 kind="industry_statistic", where=(f"naics_code_as_reported={g.cbp_code}",), sources=_SRC,
                 caveat=_READ + f"This group is broader than the sector: it holds {g.broader_because}. Open the "
                        "cell for establishments, employment and payroll with their noise flags.")
        for g in GROUPS) + (
        Analytic("national-coverage-all-technologies", "National population by number of providers, every technology together (June 2021)",
                 kind="coverage_count", where=("area_type_as_reported=nation", "technology_code_as_reported=acfosw"),
                 sources=_FCC, caveat=_COVER + _CODES + "Satellite is included, which reaches nearly everywhere on "
                 "paper; read the figures with that in mind."),
        Analytic("national-coverage-without-satellite", "National population by number of providers, every technology but satellite (June 2021)",
                 kind="coverage_count", where=("area_type_as_reported=nation", "technology_code_as_reported=acfow"),
                 sources=_FCC, caveat=_COVER + _CODES),
        Analytic("national-coverage-at-25-mbps", "National population by number of providers at speed 25 (June 2021)",
                 kind="coverage_count", where=("area_type_as_reported=nation", "speed_as_reported=25"),
                 sources=_FCC, caveat=_COVER + _CODES + "Both technology groupings are listed; they overlap and must "
                 "not be added together."),
        Analytic("state-coverage-rows-by-state", "How many state rows are held for each state id",
                 kind="coverage_count", where=("area_type_as_reported=state",), count_by="area_id_as_reported",
                 sources=_FCC, caveat=_COVER + "This counts the rows held, not people. A state with fewer rows has "
                 "no row for some category, such as tribal population; that is the table's shape, not a finding. "
                 "Ids are the FCC's two-digit state codes."),
        Analytic("coverage-rows-by-speed", "How many rows are held for each speed",
                 kind="coverage_count", count_by="speed_as_reported", sources=_FCC,
                 caveat=_COVER + "This counts the rows held, not people."),
    ),
))

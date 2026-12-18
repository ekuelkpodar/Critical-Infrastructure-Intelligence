"""Food and Agriculture Intelligence module: the sector's industries in the economic engine's statistics.

The sector runs from farms through processing and storage to stores and
restaurants. This module looks its stages up under the nearest industry
group County Business Patterns publishes at the levels held.

Two limits come first. County Business Patterns leaves crop and animal
production out by design, so nothing here is about farms, ranches or what
they grow: the "agriculture" cells hold forestry, fishing and support
services only. And every group is broader than the stage it is read for:
nondurable-goods wholesalers sell paper and medicines as well as
groceries, and warehousing is all warehousing, not cold storage.

So a figure is about the industry group, never about the sector's
facilities. The reading is this module's; it is not a classification by
CISA, USDA, FDA or the Census Bureau, and it says nothing about whether
any business belongs to the sector or any rule applies to it.

The module also reads the recall engine's FDA enforcement reports for food:
every report FDA dated inside one window of three months, counted by FDA's
classification, by voluntary or mandated, and by the state FDA records for
the firm. It is not the recall list, not an alert and not a recall's
current status. Meat, poultry and egg products are recalled by the USDA
and are not in it.

The module binds no source and names no farm, plant, store or owner.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ..modules import Analytic, Module, register


class IndustryGroup(BaseModel):
    """An industry group this module reads for one stage of the sector, and the code it is held under."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    slug: str
    stages: tuple[str, ...] = Field(min_length=1)       # the stages of the sector the group is read for
    group: str                                           # the industry group's name, in plain words
    cbp_code: str = Field(pattern=r"^(?:\d{2}----|\d{3}///)$")   # as County Business Patterns writes it
    broader_because: str                                 # what else the group holds, or what it leaves out


GROUPS = (
    IndustryGroup(slug="food-manufacturing", stages=("food manufacturing", "slaughter", "feed manufacturing"),
                  group="food manufacturing (NAICS 311)", cbp_code="311///",
                  broader_because="every kind of food and feed plant together, from bakeries to slaughter; no stage "
                                  "can be told apart at this level"),
    IndustryGroup(slug="beverage-and-tobacco-manufacturing", stages=("beverage manufacturing",),
                  group="beverage and tobacco product manufacturing (NAICS 312)", cbp_code="312///",
                  broader_because="tobacco products together with soft drinks, bottled water, breweries and wineries"),
    IndustryGroup(slug="nondurable-goods-wholesale", stages=("wholesale distribution",),
                  group="merchant wholesalers, nondurable goods (NAICS 424)", cbp_code="424///",
                  broader_because="grocery and farm-product wholesalers together with paper, medicines, clothing, "
                                  "chemicals and petroleum"),
    IndustryGroup(slug="warehousing-and-storage", stages=("cold storage",),
                  group="warehousing and storage (NAICS 493)", cbp_code="493///",
                  broader_because="every kind of warehouse; refrigerated storage is a small part and cannot be told "
                                  "apart at this level"),
    IndustryGroup(slug="food-and-beverage-stores", stages=("food retail",),
                  group="food and beverage stores (NAICS 445)", cbp_code="445///",
                  broader_because="supermarkets together with convenience, specialty and liquor stores; food sold "
                                  "by general merchandise stores is not in it"),
    IndustryGroup(slug="food-services-and-drinking-places", stages=("food service",),
                  group="food services and drinking places (NAICS 722)", cbp_code="722///",
                  broader_because="restaurants together with caterers, cafeterias and bars"),
    IndustryGroup(slug="agriculture-support-activities", stages=("support for crop and animal production",),
                  group="support activities for agriculture and forestry (NAICS 115)", cbp_code="115///",
                  broader_because="services to farms together with services to forestry; the farms themselves are "
                                  "not counted by this source"),
    IndustryGroup(slug="agriculture-forestry-fishing-covered-part", stages=("agricultural production",),
                  group="agriculture, forestry, fishing and hunting, the part this source covers (NAICS 11)",
                  cbp_code="11----",
                  broader_because="forestry, fishing, hunting and support services only; crop and animal production "
                                  "are left out of County Business Patterns, so this is not a count of farms"),
)

_SRC = ("census-cbp",)
_FDA = ("openfda",)
_FOOD = ("category=food",)
_RECALLS = ("Counts of the FDA food recall reports held: every report FDA dated from 1 September to 30 November "
            "2026, as FDA had it on the day asked, not the recall list, so a count describes that window and "
            "nothing before or after it. Not an alert and not a recall's "
            "current status; status is never loaded. Being named in a report says nothing about fault, and nothing "
            "here says any product on a shelf is affected. FDA's reports leave out meat, poultry and egg products, "
            "which the USDA recalls. ")
_READ = ("County Business Patterns cells as held: a pilot of one state and one year. Counts by industry group; no "
         "business is named and none may be identified from them. The source leaves crop and animal production "
         "out, so nothing here is about farms. Matching the sector's stages to these groups is this module's own "
         "reading, not CISA's or the Bureau's. ")

MODULE = register(Module(
    module_id="food-ag", kind="sector", version="1", sector_ids=("food-ag",),
    summary="The industry groups nearest the sector's stages (food and beverage manufacturing, wholesale, storage, "
            "stores, food service, farm support) looked up in the economic engine's statistics, with no farm counts "
            "because the source leaves farms out; and counts over the recall engine's FDA food recall reports. "
            "Binds no source.",
    schemas={"industry_group": IndustryGroup},
    consumes=_SRC + _FDA,
    analytics=tuple(
        Analytic(f"{g.slug}-statistics", f"Statistics held for {g.group}, read for {' / '.join(g.stages)}",
                 kind="industry_statistic", where=(f"naics_code_as_reported={g.cbp_code}",), sources=_SRC,
                 caveat=_READ + f"This group is not the sector: it holds {g.broader_because}. Open the cell for "
                        "establishments, employment and payroll with their noise flags.")
        for g in GROUPS) + (
        Analytic("food-recall-reports-by-classification", "Food recall reports held, counted by FDA's classification",
                 kind="recall", where=_FOOD, count_by="classification_as_reported", sources=_FDA,
                 caveat=_RECALLS + "The class is FDA's, copied; it describes the report, not any firm."),
        Analytic("food-recall-reports-by-voluntary-or-mandated", "Food recall reports held, counted by voluntary or mandated as FDA records it",
                 kind="recall", where=_FOOD, count_by="voluntary_or_mandated_as_reported", sources=_FDA,
                 caveat=_RECALLS + "FDA's own wording, copied. A report without it is counted apart, under no wording."),
        Analytic("food-recall-reports-by-firm-state", "Food recall reports held, counted by the state FDA records for the firm",
                 kind="recall", where=_FOOD, count_by="firm_state_as_reported", sources=_FDA,
                 caveat=_RECALLS + "The state is the recalling firm's address as FDA records it, not where a product "
                        "was made or sold. A report with no state recorded is counted apart, under no state."),
    ),
))

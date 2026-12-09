"""Nuclear Reactors, Materials, and Waste Intelligence module: licensed power reactor units.

The NRC publishes a list of power reactor units: each unit's name, docket
and licence number, reactor type, owner or operator and NRC region, and a
location given as a distance from a named town. Only that town's state is
kept, and it is not necessarily the unit's own state. This module records that list, whole, as the NRC's page shows it.

It is a list of licences. It says nothing about a unit's condition, safety
record, output or whether it is running today. Positions, distances from
towns, emergency planning zones, inspection findings, spent fuel, security
and anything safeguards-related are not loaded and will not be. Nothing
ranks or compares units. Research reactors, units being decommissioned,
materials licensees and waste sites have no data yet.
"""
from __future__ import annotations

from ..modules import Analytic, DatasetBinding, Module, register
from ..ontology import Extension

FACTS = (
    ("license_number", "license_number_as_reported"),
    ("reactor_type", "reactor_type_as_reported"),
    ("reference_state", "reference_town_state_as_reported"),
    ("owner_operator", "owner_or_operator_as_reported"),
    ("nrc_region", "nrc_region_as_reported"),
)


def _subject(rec) -> tuple:
    return ("reactor_unit", "nrc-docket", rec["docket"], rec.get("plant_name", ""))


def _load(rec, mint, edge, fact) -> None:
    unit = mint(*_subject(rec))
    for column, name in FACTS:
        if rec.get(column):
            # The NRC's column is "Owner/Operator": it is kept as one name and not split into two roles.
            fact(unit, name, rec[column], {"docket": rec["docket"], column: rec[column]})


_LIST = ("Power reactor units as the NRC's page listed them on the day it was read. A list of licences: it says "
         "nothing about a unit's condition, safety or output, or whether any rule applies beyond what the NRC "
         "itself states. Counted, never ranked. ")
_SRC = ("nrc-adams",)

MODULE = register(Module(
    module_id="nuclear", kind="sector", version="1", sector_ids=("nuclear",),
    summary="Licensed power reactor units as the NRC lists them: docket, licence number, reactor type, "
            "owner or operator, NRC region and the state of the town the NRC measures the location from. No positions, findings, fuel or security detail.",
    ontology=Extension(kinds=frozenset({"reactor_unit"})),
    datasets=(DatasetBinding(
        source_id="nrc-adams", record_id=lambda rec: rec["docket"], subject=_subject, load=_load,
        date_field="", date_means="the page gives no date for a row",
        show=("plant_name", "reactor_type", "reference_state", "owner_operator"),
        caveat=_LIST + "The NRC gives each location as a distance from a named town. Only the two-letter state of that "
               "town is kept, and it is the town's state, not necessarily the unit's: a unit near a border can "
               "be measured from a town in the next state. The distance and town are never kept. Research use only.",
    ),),
    analytics=(
        Analytic("reactor-units-by-type", "Power reactor units counted by reactor type", kind="reactor_unit",
                 count_by="reactor_type_as_reported", sources=_SRC,
                 caveat=_LIST + "PWR is a pressurized-water reactor, BWR a boiling-water reactor."),
        Analytic("reactor-units-by-reference-town-state",
                 "Power reactor units counted by the state of the town the NRC measures from", kind="reactor_unit",
                 count_by="reference_town_state_as_reported", sources=_SRC,
                 caveat=_LIST + "This is the state of the reference town in the NRC's location text, not the state "
                        "the unit is in; the two differ for units near a border, so this is not a count of "
                        "units per state. The page does not give the unit's own state."),
        Analytic("reactor-units-by-nrc-region", "Power reactor units counted by NRC region", kind="reactor_unit",
                 count_by="nrc_region_as_reported", sources=_SRC,
                 caveat=_LIST + "The region is the NRC office that oversees the unit."),
        Analytic("reactor-units-by-owner-or-operator", "Power reactor units counted by the owner or operator the NRC names",
                 kind="reactor_unit", count_by="owner_or_operator_as_reported", sources=_SRC,
                 caveat=_LIST + "The NRC's column is \"Owner/Operator\" and is not split into the two roles. The "
                        "name is the NRC's spelling and is not matched to any other source's."),
    ),
))

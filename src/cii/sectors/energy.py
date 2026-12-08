"""Energy Intelligence module: EIA plant-level generation by fuel.

Written against the EIA adapter's normalized rows and tested on synthetic
rows only: the EIA source has never been fetched, because it needs a key.
Field names (plantCode, fuel2002, generation ...) are unconfirmed until then.
"""
from __future__ import annotations

from ..datasets import iso
from ..modules import Analytic, DatasetBinding, Module, register
from ..ontology import Extension


def _record_id(rec) -> str:
    return "/".join(str(rec.get(k, "-")) for k in ("plantCode", "fuel2002", "primeMover", "period"))


def _subject(rec) -> tuple:
    return ("facility", "eia-plant", str(rec["plantCode"]), str(rec.get("plantName", "")))


def _load(rec, mint, edge, fact) -> None:
    plant = mint(*_subject(rec))
    ident = {"plantCode": rec["plantCode"], "period": rec["period"]}
    if rec.get("state"):
        edge(plant, "LOCATED_IN", f"jurisdiction:US-{str(rec['state']).upper()}", {**ident, "state": rec["state"]})
    if rec.get("fuel2002"):
        fuel = mint("fuel", "eia-fuel", str(rec["fuel2002"]), str(rec.get("fuelTypeDescription", "")))
        edge(plant, "USES_FUEL", fuel, {**ident, "fuel2002": rec["fuel2002"]}, iso(str(rec["period"])))
    if "generation" in rec:   # a value the source left out stays absent; it is never read as zero
        fact(plant, "net_generation_as_reported",
             {"period": rec["period"], "fuel": rec.get("fuel2002"), "value": rec["generation"],
              "units": rec.get("generation-units")},
             {**ident, "fuel2002": rec.get("fuel2002"), "generation": rec["generation"],
              "generation-units": rec.get("generation-units")}, iso(str(rec["period"])))


MODULE = register(Module(
    module_id="energy", kind="sector", version="1", sector_ids=("energy",),
    summary="Power plants, the fuels they report using and their reported generation.",
    ontology=Extension(
        kinds=frozenset({"fuel"}),
        predicates={"USES_FUEL": ({"facility", "asset"}, {"fuel"})},
    ),
    datasets=(DatasetBinding(
        source_id="eia", record_id=_record_id, subject=_subject, load=_load,
        date_field="period", date_means="the first day of the reporting period",
        show=("plantName", "state", "fuel2002", "generation", "generation-units"),
        caveat="Figures are as EIA reports them. The copy held is capped at the source's row limit and may be a "
               "sample; a missing value is not a zero.",
    ),),
    analytics=(Analytic("plants-by-fuel", "Power plants counted by the fuels they report using", kind="facility",
                        follow=("USES_FUEL",), count_by="related", sources=("eia",),
                        caveat="A plant reporting several fuels is counted under each. The copy held may be a "
                               "sample capped at the source's row limit. No real EIA data is held yet."),),
))

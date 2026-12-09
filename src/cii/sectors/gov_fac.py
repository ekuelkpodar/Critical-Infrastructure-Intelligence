"""Government Facilities Intelligence module: counts of GSA-held property assets.

GSA publishes an inventory of the property it owns and leases. This module
holds counts from it and nothing else: how many assets GSA lists in each
state or territory, by GSA's owned-or-leased indicator and by asset type,
as GSA's own data service counted them on the day asked.

The inventory itself names real sites, with addresses, positions and
contacts. None of that is requested, stored or loaded, and it will not be.
A count says how many assets GSA lists. It says nothing about any
building, who works in it, its condition or its security.

GSA's inventory is not the federal estate: other agencies hold property it
does not list, and state, local and tribal facilities, schools and
election sites are not in it at all.
"""
from __future__ import annotations

from ..modules import Analytic, DatasetBinding, Module, register
from ..ontology import Extension

FACTS = (
    ("state_code", "state_code_as_reported"),
    ("owned_or_leased_indicator", "owned_or_leased_indicator_as_reported"),
    ("asset_type", "asset_type_as_reported"),
    ("asset_count", "asset_count_as_reported"),
)


def _subject(rec) -> tuple:
    return ("property_count", "gsa-iolp", rec["count_id"],
            f"GSA assets: state {rec.get('state_code', '(none given)')}, indicator "
            f"{rec.get('owned_or_leased_indicator', '(none given)')}, type {rec.get('asset_type', '(none given)')}")


def _load(rec, mint, edge, fact) -> None:
    cell = mint(*_subject(rec))
    for column, name in FACTS:
        if column in rec:
            fact(cell, name, rec[column], {"count_id": rec["count_id"], column: rec[column]})


_COUNTS = ("Counts of assets in GSA's Inventory of Owned and Leased Properties, as GSA's data service counted them on "
           "the day asked. A count names no site: no building, address, position or contact is requested or held. It "
           "says nothing about any building's use, condition or security. GSA's inventory is not the whole federal "
           "estate. Counts are listed, never ranked; the order of a list carries no meaning and nothing is added up "
           "here. ")
_SRC = ("gsa-buildings",)

MODULE = register(Module(
    module_id="gov-fac", kind="sector", version="1", sector_ids=("gov-fac",),
    summary="Counts of GSA-held property assets by state or territory, owned-or-leased indicator and asset type. "
            "Counts only: no building, address or position is requested or held.",
    ontology=Extension(kinds=frozenset({"property_count"})),
    datasets=(DatasetBinding(
        source_id="gsa-buildings", record_id=lambda rec: rec["count_id"], subject=_subject, load=_load,
        date_field="", date_means="a count is as of the day the service was asked; GSA updates the inventory weekly",
        show=("state_code", "owned_or_leased_indicator", "asset_type", "asset_count"),
        caveat=_COUNTS + "GSA's indicator is F for federally owned and L for leased. A group with no state, indicator "
               "or type recorded is kept without that value. Counts by state only, by the owner's decision. "
               "Research use only.",
    ),),
    analytics=(
        Analytic("gsa-owned-asset-counts", "Counts of federally owned assets in GSA's inventory, by state and asset type",
                 kind="property_count", where=("owned_or_leased_indicator_as_reported=F",), sources=_SRC,
                 caveat=_COUNTS + "Indicator F: federally owned."),
        Analytic("gsa-leased-asset-counts", "Counts of leased assets in GSA's inventory, by state and asset type",
                 kind="property_count", where=("owned_or_leased_indicator_as_reported=L",), sources=_SRC,
                 caveat=_COUNTS + "Indicator L: leased. A count of assets, not of leases; one asset can have several."),
        Analytic("gsa-count-groups-by-asset-type", "How many state-and-indicator groups are held for each asset type",
                 kind="property_count", count_by="asset_type_as_reported", sources=_SRC,
                 caveat=_COUNTS + "This counts the groups held, not assets: a type that appears in 50 groups is "
                        "listed in 50 state-and-indicator combinations, however many assets that is."),
        Analytic("gsa-count-groups-by-indicator", "How many state-and-type groups are held for each owned-or-leased indicator",
                 kind="property_count", count_by="owned_or_leased_indicator_as_reported", sources=_SRC,
                 caveat=_COUNTS + "This counts the groups held, not assets."),
    ),
))

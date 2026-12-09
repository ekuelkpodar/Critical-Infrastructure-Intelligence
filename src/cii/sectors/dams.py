"""Dams Intelligence module: summary counts from the National Inventory of Dams.

The Army Corps of Engineers keeps the National Inventory of Dams. This
module holds counts from the inventory's own summaries, for the nation and
for one pilot state: how many dam systems are listed, and how many by
primary purpose, owner category, dam type and decade completed.

Nothing about a single dam is requested, stored or loaded: no name,
position, owner name, hazard potential classification, condition
assessment, emergency-plan status or risk note. The summaries also carry
counts by hazard class and emergency-plan status; this module does not
read them. Nothing is ranked.

A count says how many dam systems the inventory lists. It says nothing
about the safety of any dam or of dams in a place. Levees, locks and what
lies downstream of a dam have no data here.
"""
from __future__ import annotations

from ..modules import Analytic, DatasetBinding, Module, register
from ..ontology import Extension

GROUPS = {"purpose": "primary purpose", "owner": "owner category", "type": "dam type",
          "year": "the period the dam was completed in"}


def _subject(rec) -> tuple:
    what = "all dam systems" if rec["group"] == "total" else f"{rec['group']} {rec['category']}"
    return ("dam_count", "usace-nid", rec["count_id"], f"NID {rec['context']} {rec['context_key']}: {what}")


def _load(rec, mint, edge, fact) -> None:
    cell = mint(*_subject(rec))
    ident = {"count_id": rec["count_id"]}
    fact(cell, "context_as_reported", rec["context"], {**ident, "context": rec["context"]})
    fact(cell, "context_key_as_reported", rec["context_key"], {**ident, "context_key": rec["context_key"]})
    fact(cell, "breakdown", rec["group"], {**ident, "group": rec["group"]})          # which of the source's breakdowns
    if "category" in rec:
        fact(cell, "category_as_reported", rec["category"], {**ident, "category": rec["category"]})
    fact(cell, "count_as_reported", rec["count"], {**ident, "count": rec["count"]})   # 0 is kept: the source says zero


_COUNTS = ("Counts of dam systems from the National Inventory of Dams' own summaries, for the nation and one pilot "
           "state, as given on the day asked. A count names no dam: no dam, position, owner name, hazard class, "
           "condition or emergency-plan status is requested or read. It says nothing about the safety of any dam or "
           "of dams in a place. Counts are listed, never ranked; the order of a list carries no meaning and nothing "
           "is added up here. ")
_SRC = ("usace-nid",)

MODULE = register(Module(
    module_id="dams", kind="sector", version="1", sector_ids=("dams",),
    summary="Counts of dam systems from the National Inventory of Dams' summaries, for the nation and one pilot "
            "state: total, and by primary purpose, owner category, dam type and period completed. No dam is named; "
            "no hazard, condition or position is read.",
    ontology=Extension(kinds=frozenset({"dam_count"})),
    datasets=(DatasetBinding(
        source_id="usace-nid", record_id=lambda rec: rec["count_id"], subject=_subject, load=_load,
        date_field="", date_means="a count is as of the day the inventory was asked",
        show=("context_key", "group", "category", "count"), artifact_index=lambda rec: rec["page"],
        caveat=_COUNTS + "Category names are the source's own short labels. A dam can have more than one purpose, "
               "so purpose counts can add up to more than the total. The owner category \"private\" is a count; no "
               "owner is named. The source states nothing about reuse; approved by the owner for a narrow "
               "inventory. Research use only.",
    ),),
    analytics=(
        Analytic("dam-system-totals", "How many dam systems the inventory lists, for the nation and the pilot state",
                 kind="dam_count", where=("breakdown=total",), sources=_SRC, caveat=_COUNTS),
        *(Analytic(f"dam-counts-by-{slug}", f"Counts of dam systems by {label}",
                   kind="dam_count", where=(f"breakdown={group}",), sources=_SRC,
                   caveat=_COUNTS + note)
          for group, slug, label, note in (
              ("purpose", "primary-purpose", GROUPS["purpose"],
               "A dam can have more than one purpose, so these can add up to more than the total."),
              ("owner", "owner-category", GROUPS["owner"],
               "Owner categories are the source's. \"private\" is a count of dam systems; no owner is named."),
              ("type", "dam-type", GROUPS["type"], "Dam types are the source's short labels."),
              ("year", "period-completed", GROUPS["year"],
               "Periods are the source's. \"undetermined\" means the inventory gives no year, not that a dam is new or old."),
          )),
    ),
))

"""Product recall engine: FDA recall enforcement reports for drugs, devices and food.

An engine serves every sector. This one records what openFDA's enforcement
reports say: a recall, FDA's classification of it, the kind of product, and
the firm the report names. Healthcare reads the reports as a whole; Food
and Agriculture reads the food ones.

openFDA's own caution is honoured here: recall status and termination are
never loaded or compared, so this cannot be used to follow a recall's
lifecycle, and nothing here is an alert. What is held is every report FDA
dated inside one window of three months, never the recall list before or
after it. Being named
in a report says nothing about fault, and nothing here says a product
anyone holds is affected.

FDA's reports do not cover meat, poultry or egg products, which the USDA
recalls; none of those are here.
"""
from __future__ import annotations

import hashlib

from ..datasets import BOOKKEEPING, iso
from ..modules import DatasetBinding, Module, register
from ..ontology import Extension
from ..planner import canonical_json

CATEGORIES = ("drug", "device", "food")
# Fields that would track a recall's lifecycle; see the module note.
LIFECYCLE = ("status", "termination_date")


def recall_id(rec) -> str:
    if rec.get("recall_number"):
        return rec["recall_number"]
    stable = {k: v for k, v in rec.items() if k not in (*BOOKKEEPING, *LIFECYCLE)}
    return f"{rec['category']}/event-{rec['event_id']}/{hashlib.sha256(canonical_json(stable).encode()).hexdigest()[:12]}"


def _subject(rec) -> tuple:
    return ("recall", "openfda-recall", recall_id(rec), (rec.get("product_description") or "")[:120])


def _load(rec, mint, edge, fact) -> None:
    rid = recall_id(rec)
    recall = mint(*_subject(rec))
    firm = mint("organization", "openfda-firm", rec["recalling_firm"], rec["recalling_firm"])
    # NAMED_IN is neutral: the firm is the one the report names. It says nothing about fault or outcome.
    edge(firm, "NAMED_IN", recall, {"recall": rid, "recalling_firm": rec["recalling_firm"]},
         iso(rec.get("recall_initiation_date")))
    for key, name in (("category", "category"), ("classification", "classification_as_reported"),
                      ("product_type", "product_type"), ("voluntary_mandated", "voluntary_or_mandated_as_reported"),
                      ("report_date", "report_date"), ("recall_initiation_date", "recall_initiation_date"),
                      ("state", "firm_state_as_reported"), ("country", "firm_country_as_reported"),
                      ("reason_for_recall", "reason_as_reported")):
        if rec.get(key):
            fact(recall, name, rec[key], {"recall": rid, key: rec[key]})


MODULE = register(Module(
    module_id="recalls", kind="engine", version="2",
    summary="FDA recall enforcement reports for drugs, devices and food, and the firms they name: one "
            "window of three months of report dates, without recall status. Not an alert.",
    ontology=Extension(
        kinds=frozenset({"recall"}),
        widen={"NAMED_IN": (set(), {"recall"})},
    ),
    datasets=(DatasetBinding(
        source_id="openfda", record_id=recall_id, subject=_subject, load=_load,
        date_field="report_date", date_means="the date of the FDA enforcement report that carries the record",
        show=("category", "recalling_firm", "classification", "product_type", "state"),
        not_compared=LIFECYCLE, artifact_index=lambda rec: CATEGORIES.index(rec["category"]),
        caveat="One window: every report FDA dated from 1 September to 30 November 2026, as FDA had it on the day asked. Not the recall list before or after it, and FDA revises reports. "
               "Not an alert, and not a record of a recall's current status: the source says this "
               "data must not be used for either.",
    ),),
))

"""Healthcare Intelligence module: FDA recall enforcement reports.

openFDA's own caution is honoured here: recall status and termination are
never loaded or compared, so this cannot be used to follow a recall's
lifecycle, and nothing here is an alert.
"""
from __future__ import annotations

import hashlib

from ..datasets import BOOKKEEPING, iso
from ..modules import Analytic, DatasetBinding, Module, register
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


_SAMPLE = ("Counts of the reports held: a bounded sample of the most recently reported records, not the recall "
           "list. Being named in a report says nothing about fault. Not an alert and not a recall's current status.")

MODULE = register(Module(
    module_id="health", kind="sector", version="1", sector_ids=("health",),
    summary="FDA recall enforcement reports for drugs, devices and food, and the firms they name.",
    ontology=Extension(
        kinds=frozenset({"recall"}),
        widen={"NAMED_IN": (set(), {"recall"})},
    ),
    datasets=(DatasetBinding(
        source_id="openfda", record_id=recall_id, subject=_subject, load=_load,
        date_field="report_date", date_means="the date of the FDA enforcement report that carries the record",
        show=("category", "recalling_firm", "classification", "product_type", "state"),
        not_compared=LIFECYCLE, artifact_index=lambda rec: CATEGORIES.index(rec["category"]),
        caveat="A bounded sample of the most recently reported records, not the full recall list. "
               "Not an alert, and not a record of a recall's current status: the source says this "
               "data must not be used for either.",
    ),),
    analytics=tuple(Analytic(aid, title, kind="recall", sources=("openfda",), caveat=_SAMPLE, **how) for aid, title, how in (
        ("recalls-by-classification", "Recall reports counted by FDA's classification",
         {"count_by": "classification_as_reported"}),
        ("recalls-by-product-type", "Recall reports counted by product type", {"count_by": "product_type"}),
        ("recalls-by-firm", "Recall reports counted by the firm each one names",
         {"follow": ("~NAMED_IN",), "count_by": "related"}),
    )),
))

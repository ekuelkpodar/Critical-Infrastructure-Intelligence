"""Healthcare Intelligence module: FDA recall enforcement reports, and CMS's hospital list.

openFDA's own caution is honoured here: recall status and termination are
never loaded or compared, so this cannot be used to follow a recall's
lifecycle, and nothing here is an alert.

The hospital list is CMS's Hospital General Information: which hospitals
are registered with Medicare, of what type, under what ownership. CMS's
overall star rating is copied as CMS publishes it, with CMS's footnote. It
is CMS's rating, never this project's, and hospitals are never ranked by
it. Nothing here is medical advice, and nothing identifies a patient.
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


HOSPITAL_FACTS = (
    ("hospital_type", "hospital_type_as_reported"),
    ("hospital_ownership", "hospital_ownership_as_reported"),
    ("emergency_services", "emergency_services_as_reported"),
    ("meets_criteria_for_birthing_friendly_designation", "birthing_friendly_designation_as_reported"),
    ("hospital_overall_rating", "cms_overall_rating_as_reported"),
    ("hospital_overall_rating_footnote", "cms_overall_rating_footnote_as_reported"),
    ("citytown", "city_as_reported"),
    ("countyparish", "county_as_reported"),
    ("state", "state_as_reported"),
)


def _hospital(rec) -> tuple:
    # CMS's facility id is the CMS Certification Number. No link to an EPA or other id is made for the same place.
    return ("facility", "cms-ccn", rec["facility_id"], rec.get("facility_name", ""))


def _load_hospital(rec, mint, edge, fact) -> None:
    hospital = mint(*_hospital(rec))
    for column, name in HOSPITAL_FACTS:
        if rec.get(column):                             # a blank in the source stays absent
            fact(hospital, name, rec[column], {"facility_id": rec["facility_id"], column: rec[column]})


_HOSPITALS = ("A pilot sample: the hospitals CMS lists for one state. Values are CMS's own words, including "
              "\"Not Available\". The list covers hospitals registered with Medicare, not every place of care. "
              "Not medical advice and not this project's view of any hospital.")

_SAMPLE = ("Counts of the reports held: a bounded sample of the most recently reported records, not the recall "
           "list. Being named in a report says nothing about fault. Not an alert and not a recall's current status.")

MODULE = register(Module(
    module_id="health", kind="sector", version="1", sector_ids=("health",),
    summary="FDA recall enforcement reports for drugs, devices and food, and the firms they name; and the "
            "hospitals CMS lists, with type, ownership and CMS's own rating as reported.",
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
    ), DatasetBinding(
        source_id="cms-provider-data", record_id=lambda rec: rec["facility_id"], subject=_hospital, load=_load_hospital,
        date_field="", date_means="the source gives no date for a row of the hospital list",
        show=("facility_name", "hospital_type", "hospital_ownership", "emergency_services"),
        caveat=_HOSPITALS + " The star rating is CMS's and is copied with its footnote; a hospital without one is "
               "not a poor hospital. Street address and telephone number are never read. Being listed does not "
               "say which rules apply to a hospital. Research use only.",
    )),
    analytics=tuple(Analytic(aid, title, kind="facility", sources=("cms-provider-data",),
                             caveat=_HOSPITALS + " " + note, **how) for aid, title, note, how in (
        ("hospitals-by-type", "Hospitals counted by CMS's hospital type",
         "The type is CMS's category, copied.", {"count_by": "hospital_type_as_reported"}),
        ("hospitals-by-ownership", "Hospitals counted by ownership as CMS records it",
         "Ownership is CMS's category, not a statement of who controls a hospital.",
         {"count_by": "hospital_ownership_as_reported"}),
        ("hospitals-by-emergency-services", "Hospitals counted by whether CMS records emergency services",
         "CMS's yes or no at the time of its file; it does not say a department is open now.",
         {"count_by": "emergency_services_as_reported"}),
        ("hospitals-by-cms-overall-rating", "Hospitals counted by CMS's overall star rating",
         "A count per rating, never a ranking of hospitals. \"Not Available\" is CMS's answer for hospitals it "
         "does not rate, and says nothing about their care.", {"count_by": "cms_overall_rating_as_reported"}),
    )) + tuple(Analytic(aid, title, kind="recall", sources=("openfda",), caveat=_SAMPLE, **how) for aid, title, how in (
        ("recalls-by-classification", "Recall reports counted by FDA's classification",
         {"count_by": "classification_as_reported"}),
        ("recalls-by-product-type", "Recall reports counted by product type", {"count_by": "product_type"}),
        ("recalls-by-firm", "Recall reports counted by the firm each one names",
         {"follow": ("~NAMED_IN",), "count_by": "related"}),
    )),
))

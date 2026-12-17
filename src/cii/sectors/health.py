"""Healthcare Intelligence module: CMS's hospital list, and the recall engine's FDA reports.

The FDA recall enforcement reports are held by the recall engine, which
this module consumes; it binds them no longer. openFDA's own caution still
holds: recall status and termination are never loaded, and nothing here is
an alert.

The hospital list is CMS's Hospital General Information: which hospitals
are registered with Medicare, of what type, under what ownership. CMS's
overall star rating is copied as CMS publishes it, with CMS's footnote. It
is CMS's rating, never this project's, and hospitals are never ranked by
it. Nothing here is medical advice, and nothing identifies a patient.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ..modules import Analytic, DatasetBinding, Module, register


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


class HospitalListing(BaseModel):
    """What this module reads from one row of CMS's hospital list: an id, and CMS's own words for the rest."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    facility_id: str = Field(min_length=1)             # the CMS Certification Number
    hospital_type: str | None = None
    hospital_ownership: str | None = None
    emergency_services: str | None = None
    meets_criteria_for_birthing_friendly_designation: str | None = None
    hospital_overall_rating: str | None = None         # CMS's rating as text, "Not Available" included
    hospital_overall_rating_footnote: str | None = None
    citytown: str | None = None
    countyparish: str | None = None
    state: str | None = None


def _hospital(rec) -> tuple:
    # CMS's facility id is the CMS Certification Number. No link to an EPA or other id is made for the same place.
    return ("facility", "cms-ccn", rec["facility_id"], rec.get("facility_name", ""))


def _load_hospital(rec, mint, edge, fact) -> None:
    hospital = mint(*_hospital(rec))
    row = HospitalListing(facility_id=rec["facility_id"], **{c: rec[c] for c, _ in HOSPITAL_FACTS if rec.get(c)})
    for column, name in HOSPITAL_FACTS:
        value = getattr(row, column)
        if value:                                       # a blank in the source stays absent
            fact(hospital, name, value, {"facility_id": row.facility_id, column: value})


_HOSPITALS = ("A pilot sample: the hospitals CMS lists for one state. Values are CMS's own words, including "
              "\"Not Available\". The list covers hospitals registered with Medicare, not every place of care. "
              "Not medical advice and not this project's view of any hospital.")

_NOT_FOOD = ("category!=food",)                       # food reports are Food and Agriculture's to count
_SAMPLE = ("Counts of the drug and device reports held; food reports are left to Food and Agriculture. A "
           "single window, every report FDA dated from 1 September to 30 November 2026, as FDA had it on the "
           "day asked, not the recall list. Being named in a report says nothing about fault. Not an alert and not a recall's current status.")

MODULE = register(Module(
    module_id="health", kind="sector", version="3", sector_ids=("health",),
    summary="The hospitals CMS lists, with type, ownership and CMS's own rating as reported; and questions over "
            "the recall engine's FDA enforcement reports, which this module consumes.",
    schemas={"hospital_listing": HospitalListing},
    consumes=("openfda",),
    datasets=(DatasetBinding(
        source_id="cms-provider-data", record_id=lambda rec: rec["facility_id"], subject=_hospital, load=_load_hospital,
        date_field="", date_means="the source gives no date for a row of the hospital list",
        show=("facility_name", "hospital_type", "hospital_ownership", "emergency_services"),
        caveat=_HOSPITALS + " The star rating is CMS's and is copied with its footnote; a hospital without one is "
               "not a poor hospital. Street address and telephone number are never read. Being listed does not "
               "say which rules apply to a hospital. Research use only.",
    ),),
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
    )) + tuple(Analytic(aid, title, kind="recall", where=_NOT_FOOD, sources=("openfda",), caveat=_SAMPLE, **how) for aid, title, how in (
        ("recalls-by-classification", "Drug and device recall reports counted by FDA's classification",
         {"count_by": "classification_as_reported"}),
        ("recalls-by-product-type", "Drug and device recall reports counted by product type", {"count_by": "product_type"}),
        ("recalls-by-firm", "Drug and device recall reports counted by the firm each one names",
         {"follow": ("~NAMED_IN",), "count_by": "related"}),
    )),
))

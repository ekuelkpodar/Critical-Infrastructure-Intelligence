"""Defensive cybersecurity engine: publicly listed exploited vulnerabilities.

An engine serves every sector. This one records what CISA's Known Exploited
Vulnerabilities catalog says: a vulnerability, the product it names, and the
vendor. It is defensive reference data. It does not say that any system in
any sector is affected, and it holds no exploit detail.
"""
from __future__ import annotations

from ..datasets import iso
from ..modules import DatasetBinding, Module, register
from ..ontology import Extension


def _subject(rec) -> tuple:
    return ("vulnerability", "cve", rec["cveID"], rec["vulnerabilityName"])


def _load(rec, mint, edge, fact) -> None:
    vuln = mint(*_subject(rec))
    vendor = mint("organization", "cisa-kev-vendor", rec["vendorProject"], rec["vendorProject"])
    product = mint("product", "cisa-kev-product", f"{rec['vendorProject']}/{rec['product']}", rec["product"])
    names = {"cveID": rec["cveID"], "vendorProject": rec["vendorProject"], "product": rec["product"]}
    added = iso(rec["dateAdded"])
    edge(vuln, "AFFECTS", product, names, added)
    edge(product, "PRODUCED_BY", vendor, names)
    fact(vuln, "listed_in_cisa_kev_on", rec["dateAdded"], {"cveID": rec["cveID"], "dateAdded": rec["dateAdded"]}, added)
    fact(vuln, "cisa_due_date", rec["dueDate"], {"cveID": rec["cveID"], "dueDate": rec["dueDate"]})
    for key, name in (("knownRansomwareCampaignUse", "known_ransomware_campaign_use_as_reported"), ("cwes", "cwes")):
        if key in rec:
            fact(vuln, name, rec[key], {"cveID": rec["cveID"], key: rec[key]})


MODULE = register(Module(
    module_id="cyber", kind="engine", version="1",
    summary="Publicly listed exploited vulnerabilities, the products they name and their vendors.",
    ontology=Extension(
        kinds=frozenset({"vulnerability"}),
        # As the source lists it; not a finding about any system.
        predicates={"AFFECTS": ({"vulnerability"}, {"product", "technology"})},
    ),
    datasets=(DatasetBinding(
        source_id="cisa-kev", record_id=lambda rec: rec["cveID"], subject=_subject, load=_load,
        date_field="dateAdded", date_means="the date CISA says it added the entry to the catalog",
        show=("vendorProject", "product", "vulnerabilityName", "dueDate", "knownRansomwareCampaignUse"),
        caveat="An entry says CISA lists the vulnerability as exploited. It does not say any system here is affected.",
    ),),
))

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


def _nvd_subject(rec) -> tuple:
    return ("vulnerability", "cve", rec["id"], "")      # the same CVE id CISA uses: one entity, two sources


def _nvd_load(rec, mint, edge, fact) -> None:
    """What NVD publishes for a CVE, copied as given. A score describes the vulnerability, not any system."""
    vuln = mint(*_nvd_subject(rec))
    ident = {"id": rec["id"]}
    for key, name in (("published", "nvd_published"), ("lastModified", "nvd_last_modified"),
                      ("vulnStatus", "nvd_status_as_published")):
        if rec.get(key):
            fact(vuln, name, rec[key], {**ident, key: rec[key]})
    for metric in rec["cvss"]:
        fact(vuln, "nvd_cvss_as_published", dict(metric), {**ident, "cvss": dict(metric)})
    for weakness in rec["cwes"]:
        fact(vuln, "nvd_weakness_as_published", dict(weakness), {**ident, "cwes": dict(weakness)})
    if rec["cpes"]:
        fact(vuln, "nvd_vulnerable_cpe_criteria",
             {"count": rec["cpe_count"], "listed": list(rec["cpes"]), "truncated": rec["cpe_count"] > len(rec["cpes"])},
             {**ident, "cpes": list(rec["cpes"]), "cpe_count": rec["cpe_count"]})
    for name in rec.get("cpe_names", ()):
        # One fact per identifier, so they can be counted. The names in it are NVD's, not CISA's.
        fact(vuln, "nvd_vulnerable_cpe_as_published", dict(name), {**ident, "cpe_names": dict(name)})


MODULE = register(Module(
    module_id="cyber", kind="engine", version="3",
    summary="Publicly listed exploited vulnerabilities, the products they name, their vendors, and what NVD "
            "publishes about them (severity scores, weakness types, affected-product identifiers).",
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
    ), DatasetBinding(
        source_id="nvd", record_id=lambda rec: rec["id"], subject=_nvd_subject, load=_nvd_load,
        date_field="lastModified", date_means="the day NVD says it last changed the record",
        show=("vulnStatus", "published"), artifact_index=lambda rec: rec["page"],
        caveat="Only the CVEs NVD marks as being in CISA's KEV catalog, not the database. A score describes a "
               "vulnerability in general; it does not say any system here is affected. At most 100 product "
               "identifiers are read for one CVE. This product uses the NVD "
               "API but is not endorsed or certified by the NVD.",
    )),
))

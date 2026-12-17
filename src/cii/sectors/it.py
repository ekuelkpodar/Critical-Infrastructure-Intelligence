"""Information Technology Intelligence module.

The sector's public record today is the defensive vulnerability data the
cyber engine owns: CISA's exploited-vulnerability catalog and what NVD
publishes about the same CVEs. This module does not bind those sources a
second time. It says it relies on them, adds the one record shape the
sector needs to read them (a CPE 2.3 product name), and states the
sector's questions as queries.

It adds no entity kind: products, vendors and vulnerabilities already exist
in the core and the cyber engine, and a kind nothing mints would be an
empty promise. Cloud authorizations, company filings and standards wait on
sources nobody has approved yet (FedRAMP, SEC EDGAR, NIST).

Nothing here says any system, product in use, or organization is affected.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from ..modules import Analytic, Module, register

CPE_PARTS = {"a": "application", "o": "operating system", "h": "hardware"}
_FIELDS = ("part", "vendor", "product", "version", "update", "edition", "language", "sw_edition", "target_sw",
           "target_hw", "other")


class CpeName(BaseModel):
    """A CPE 2.3 formatted string, split into its eleven attributes. '*' means any, '-' means not applicable."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    part: str
    vendor: str
    product: str
    version: str
    update: str
    edition: str
    language: str
    sw_edition: str
    target_sw: str
    target_hw: str
    other: str

    @property
    def part_label(self) -> str:
        return CPE_PARTS[self.part]


def parse_cpe(text: str) -> CpeName:
    """Read 'cpe:2.3:a:vendor:product:...'. Refuses anything else rather than guess."""
    fields, cur, i = [], "", 0
    while i < len(text):                       # a colon inside a value is written '\:'
        if text[i] == "\\" and i + 1 < len(text):
            cur += text[i:i + 2]
            i += 2
            continue
        if text[i] == ":":
            fields.append(cur)
            cur = ""
        else:
            cur += text[i]
        i += 1
    fields.append(cur)
    if fields[:2] != ["cpe", "2.3"] or len(fields) != 13 or any(f == "" for f in fields):
        raise ValueError(f"not a CPE 2.3 formatted string: {text!r}")
    if fields[2] not in CPE_PARTS:
        raise ValueError(f"unknown CPE part {fields[2]!r} in {text!r}")
    return CpeName(**dict(zip(_FIELDS, fields[2:])))


_LISTED = ("A count of entries in CISA's catalog as held, by the vendor or product name CISA gives. It says nothing "
           "about any system in use, and a vendor with more entries is not thereby less secure.")

_NVD_NAMES = ("Counted from the product identifiers NVD lists as vulnerable for each CVE, by the names NVD's own "
              "identifiers spell out. NVD's names are not CISA's and are not matched to them. A CVE usually lists "
              "several products, so the counts add up to more than the CVEs; at most 100 identifiers are read for "
              "one CVE, so a CVE with more is undercounted. Only CVEs in CISA's catalog are held. An identifier "
              "names a product in general: it says nothing about any system in use, and a vendor or product "
              "with more entries is not thereby less secure.")

MODULE = register(Module(
    module_id="it", kind="sector", version="2", sector_ids=("it",),
    summary="Defensive vulnerability intelligence for software, hardware and vendors, read from the cyber "
            "engine's records. Adds the CPE product-name schema and the sector's questions; binds no source.",
    schemas={"cpe_name": CpeName},
    consumes=("cisa-kev", "nvd"),
    analytics=(
        Analytic("exploited-by-vendor", "Exploited vulnerabilities listed by CISA, counted by vendor",
                 kind="vulnerability", follow=("AFFECTS", "PRODUCED_BY"), count_by="related",
                 sources=("cisa-kev",), caveat=_LISTED),
        Analytic("exploited-by-product", "Exploited vulnerabilities listed by CISA, counted by product",
                 kind="vulnerability", follow=("AFFECTS",), count_by="related", sources=("cisa-kev",), caveat=_LISTED),
        Analytic("exploited-critical-by-vendor",
                 "Listed vulnerabilities NVD scores CRITICAL under CVSS 3.1, counted by vendor",
                 kind="vulnerability",
                 where=("nvd_cvss_as_published.version=3.1", "nvd_cvss_as_published.baseSeverity=CRITICAL"),
                 follow=("AFFECTS", "PRODUCED_BY"), count_by="related", sources=("cisa-kev", "nvd"),
                 caveat="A score describes a vulnerability in general. A CVE NVD has not scored under 3.1 is left "
                        "out, which does not make it less severe. " + _LISTED),
        Analytic("exploited-ransomware-by-vendor",
                 "Listed vulnerabilities CISA marks as known to be used in ransomware campaigns, by vendor",
                 kind="vulnerability", where=("known_ransomware_campaign_use_as_reported=Known",),
                 follow=("AFFECTS", "PRODUCED_BY"), count_by="related", sources=("cisa-kev",),
                 caveat="CISA's own marking, copied. 'Unknown' in the source means CISA does not know, not that "
                        "there is none. " + _LISTED),
        Analytic("exploited-by-weakness", "Listed vulnerabilities counted by the weakness type NVD assigns",
                 kind="vulnerability", count_by="nvd_weakness_as_published.cwe", sources=("nvd",),
                 caveat="A CVE can carry several weakness types, so the counts add up to more than the CVEs. "
                        "Only CVEs in CISA's catalog are held, not the whole database."),
        Analytic("exploited-by-nvd-vendor", "Listed vulnerabilities counted by the vendor name in NVD's product identifiers",
                 kind="vulnerability", count_by="nvd_vulnerable_cpe_as_published.vendor", sources=("nvd",),
                 caveat=_NVD_NAMES),
        Analytic("exploited-by-nvd-product", "Listed vulnerabilities counted by the vendor and product in NVD's product identifiers",
                 kind="vulnerability", count_by="nvd_vulnerable_cpe_as_published.vendor_and_product", sources=("nvd",),
                 caveat=_NVD_NAMES),
        Analytic("exploited-by-nvd-part", "Listed vulnerabilities counted by the kind of product NVD's identifiers give",
                 kind="vulnerability", count_by="nvd_vulnerable_cpe_as_published.part", sources=("nvd",),
                 caveat=_NVD_NAMES + " The part is a for application, o for operating system, h for hardware."),
    ),
))

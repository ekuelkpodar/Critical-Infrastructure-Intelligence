"""Typed catalog records: sectors, sources, targets and sector profiles.

Everything here describes *discovery scope*. A profile, a NAICS code or a
target link is never proof that a rule applies to anyone.
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ID_RE = re.compile(r"^[a-z0-9]+(?:[-.][a-z0-9]+)*$")
HOST_RE = re.compile(r"^(?=.{1,253}$)[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceStatus(str, Enum):
    candidate = "candidate"
    verified = "verified"
    active = "active"
    degraded = "degraded"
    blocked = "blocked"
    retired = "retired"


class AuthorityRole(str, Enum):
    regulator = "regulator"
    publisher = "publisher"
    sector_coordinator = "sector_coordinator"
    funder = "funder"
    standards_body = "standards_body"
    accreditation_body = "accreditation_body"
    enforcement_authority = "enforcement_authority"
    statistical_agency = "statistical_agency"
    registry_operator = "registry_operator"


AccessClass = Literal["public_api", "public_api_key", "public_bulk", "public_web", "restricted", "unknown"]
RightsStatus = Literal["unreviewed", "approved", "metadata_only", "denied"]
ReviewStatus = Literal["candidate", "reviewed", "approved", "rejected"]
TargetKind = Literal["cfr_part", "cfr_section", "dataset", "standard", "guidance"]
Layer = Literal["federal", "state", "territorial", "tribal", "local", "private_standard"]


def _check_id(v: str) -> str:
    if not ID_RE.match(v):
        raise ValueError(f"invalid stable id {v!r}")
    return v


class Source(Strict):
    source_id: str
    name: str
    owner: str
    authority_role: AuthorityRole
    hosts: tuple[str, ...] = ()
    access: AccessClass = "unknown"
    rights_status: RightsStatus = "unreviewed"
    rate_policy: str = "unconfirmed"
    update_cadence: str = "unconfirmed"
    status: SourceStatus = SourceStatus.candidate
    adapter_status: Literal["none", "planned", "implemented"] = "none"
    # The same source's id in RegKG's config/sources.json, where one exists.
    regkg_source_id: str | None = None
    # A limit the owner attached when approving the rights, e.g. research use only. Empty: none recorded.
    use_limit: str = ""
    # Words the source asks users to display wherever its data is used. Empty: none asked.
    notice: str = ""
    notes: str = ""

    _id = field_validator("source_id")(_check_id)

    @field_validator("hosts")
    @classmethod
    def _hosts(cls, v: tuple[str, ...]) -> tuple[str, ...]:
        for h in v:
            if not HOST_RE.match(h):
                raise ValueError(f"host must be a bare lowercase DNS name: {h!r}")
        return v

    @model_validator(mode="after")
    def _promotion_rules(self) -> "Source":
        # A source may only leave `candidate` once its endpoint and terms are confirmed.
        if self.status in (SourceStatus.verified, SourceStatus.active, SourceStatus.degraded):
            if not self.hosts:
                raise ValueError(f"{self.source_id}: status {self.status.value} requires allowlisted hosts")
            if self.rights_status == "unreviewed":
                raise ValueError(f"{self.source_id}: status {self.status.value} requires a rights review")
            if self.access in ("unknown", "restricted"):
                raise ValueError(f"{self.source_id}: status {self.status.value} requires confirmed public access")
        if self.adapter_status == "implemented" and self.status == SourceStatus.candidate:
            raise ValueError(f"{self.source_id}: an implemented adapter needs a verified source")
        return self


class Target(Strict):
    """One canonical instrument or dataset. Shared across sectors, never duplicated."""

    target_id: str
    kind: TargetKind
    source_id: str
    locator: str
    label: str
    layer: Layer = "federal"
    jurisdiction: str = "US"
    status: ReviewStatus = "candidate"
    est_requests: int | None = Field(default=None, ge=0)
    est_bytes: int | None = Field(default=None, ge=0)

    _id = field_validator("target_id")(_check_id)


class Subsector(Strict):
    subsector_id: str
    label: str
    activities: tuple[str, ...] = Field(min_length=1)

    _id = field_validator("subsector_id")(_check_id)


class Sector(Strict):
    sector_id: str
    number: int = Field(ge=1, le=16)
    label: str
    aliases: tuple[str, ...] = ()
    mvp_rank: Literal[1, 2, 3]

    _id = field_validator("sector_id")(_check_id)


class SourceLink(Strict):
    source_id: str
    role: AuthorityRole


class TargetLink(Strict):
    target_id: str
    priority: Literal[1, 2, 3] = 2
    # Link status is separate from the target's own status: it says whether a
    # person has reviewed this target's *relevance to this sector*.
    relevance: ReviewStatus = "candidate"


class SectorProfile(Strict):
    sector_id: str
    taxonomy_version: str
    status: Literal["candidate", "verified"] = "candidate"
    owner: str = Field(min_length=1)
    scope: str = Field(min_length=1)
    jurisdiction: str = Field(min_length=1)
    srma_candidate: str = ""
    subsectors: tuple[Subsector, ...] = Field(min_length=1)
    sources: tuple[SourceLink, ...] = Field(min_length=1)
    targets: tuple[TargetLink, ...] = Field(min_length=1)
    required_facts: tuple[str, ...] = Field(min_length=1)
    review_policy: str = Field(min_length=1)
    known_gaps: tuple[str, ...] = Field(min_length=1)
    # Layers with no selected targets yet; reported as explicit zero denominators.
    unselected_layers: tuple[Layer, ...] = ()

    _id = field_validator("sector_id")(_check_id)


class Taxonomy(Strict):
    taxonomy_id: str
    version: str
    basis: str
    sectors: tuple[Sector, ...]

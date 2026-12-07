"""Chemical Intelligence module (the reference sector module).

Facility records -> entities and candidate assertions.

`FacilityRecord` is the normalized shape a dataset adapter must emit. Loading
one creates entities and *candidate* edges and facts, each citing the raw
artifact it came from. Nothing is reviewed on load, and no link to a legal
provision is created: relevance to a rule is a person's judgement.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .. import graph
from ..modules import Module, register
from ..planner import canonical_json
from ..store import EvidenceStore


class _R(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExternalId(_R):
    namespace: str = Field(min_length=1)   # e.g. epa-frs, cas, osha-activity
    value: str = Field(min_length=1)


class ChemicalHolding(_R):
    chemical: ExternalId                   # CAS number where the source gives one
    name: str = ""
    process: str = Field(min_length=1)     # the source's own process label
    max_quantity_lbs: float | None = None  # None = not reported


class EnforcementRecord(_R):
    id: ExternalId
    # What the source says happened. The three are different things and stay different.
    stage: Literal["inspection", "allegation", "finding", "final_action"]
    date: str | None = None
    outcome: str | None = None             # for final_action: the disposition as the source words it


class ReleaseRecord(_R):
    id: ExternalId
    date: str | None = None
    chemical: ExternalId | None = None


class FacilityRecord(_R):
    facility: ExternalId
    name: str = ""
    state: str | None = None               # two-letter code as given by the source
    operator: ExternalId | None = None
    operator_name: str = ""
    holdings: tuple[ChemicalHolding, ...] = ()
    permits: tuple[ExternalId, ...] = ()
    enforcement: tuple[EnforcementRecord, ...] = ()
    releases: tuple[ReleaseRecord, ...] = ()
    suppliers: tuple[ExternalId, ...] = ()


def load_facility_records(store: EvidenceStore, records: list[dict], *, source_id: str, artifact_id: str,
                          observed_at: str, created_by: str, method: str) -> dict:
    """Validate records and write entities plus candidate assertions. Idempotent."""
    parsed = [FacilityRecord.model_validate(r) for r in records]  # all or nothing
    made: set[str] = set()
    entities: set[str] = set()

    def mint(kind, xid: ExternalId, label=""):
        eid = store.mint_entity(kind, xid.namespace, xid.value, label)
        entities.add(eid)
        return eid

    for i, rec in enumerate(parsed):
        def prov(fragment, valid_from=None):
            # Structured evidence: the exact fragment of the record, and where it sits in the artifact.
            return dict(source_id=source_id, artifact_id=artifact_id, observed_at=observed_at,
                        jurisdiction="US", method=method, created_by=created_by, valid_from=valid_from,
                        evidence=canonical_json({"record_index": i, "fragment": fragment}))

        def edge(s, p, o, fragment, valid_from=None):
            made.add(graph.propose_edge(store, s, p, o, **prov(fragment, valid_from)))

        fac = mint("facility", rec.facility, rec.name)
        if rec.state:
            edge(fac, "LOCATED_IN", graph.ref("jurisdiction", f"US-{rec.state.upper()}"), {"state": rec.state})
        if rec.operator:
            org = mint("organization", rec.operator, rec.operator_name)
            edge(org, "OPERATES", fac, {"operator": rec.operator.model_dump()})
        for h in rec.holdings:
            frag = h.model_dump()
            proc = mint("process", ExternalId(namespace=f"{rec.facility.namespace}-process",
                                              value=f"{rec.facility.value}/{h.process}"), h.process)
            chem = mint("chemical", h.chemical, h.name)
            edge(fac, "HAS_PROCESS", proc, frag)
            edge(proc, "HANDLES", chem, frag)
            if h.max_quantity_lbs is not None:
                made.add(graph.propose_fact(store, proc, "max_quantity_lbs", h.max_quantity_lbs, **prov(frag)))
        for p in rec.permits:
            edge(fac, "HOLDS_PERMIT", mint("permit", p), {"permit": p.model_dump()})
        for e in rec.enforcement:
            frag = e.model_dump()
            if e.stage == "inspection":
                edge(fac, "INSPECTED_BY", mint("inspection", e.id), frag, e.date)
            elif e.stage == "finding":
                edge(fac, "FOUND_IN", mint("inspection", e.id), frag, e.date)
            else:
                action = mint("enforcement_action", e.id)
                edge(fac, "NAMED_IN", action, {"id": e.id.model_dump()})
                if e.stage == "allegation":
                    edge(fac, "ALLEGED_IN", action, frag, e.date)
                else:  # final_action: the outcome attaches to the action, not to the facility as a finding
                    edge(action, "DISPOSED_AS", graph.ref("literal", e.outcome or "unspecified"), frag, e.date)
        for r in rec.releases:
            frag = r.model_dump()
            edge(fac, "HAD_INCIDENT", mint("incident", r.id), frag, r.date)
        for s in rec.suppliers:
            edge(mint("organization", s), "SUPPLIES", fac, {"supplier": s.model_dump()})
    return {"records": len(parsed), "entities": len(entities), "assertions": len(made),
            "status": "candidate", "note": "Nothing loaded here is reviewed."}


# The chemical sector needs no vocabulary of its own yet: facilities, processes, chemicals,
# permits, inspections and incidents are shared by every industrial sector, so they are core.
# No dataset is bound: the EPA sources this sector uses have not been approved by the owner.
MODULE = register(Module(
    module_id="chem", kind="sector", version="1", sector_ids=("chem",),
    summary="Chemical facilities, processes, holdings, permits, enforcement stages, releases and suppliers.",
    schemas={"facility_record": FacilityRecord},
))

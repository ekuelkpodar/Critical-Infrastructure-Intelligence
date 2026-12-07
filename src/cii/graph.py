"""Sector and operational graph: typed, qualified edges stored as assertions.

Every edge is an assertion with its own source, evidence, dates and review
status. Observed facts, allegations, findings and dispositions use different
predicates and are never merged. Nothing here says a rule applies to anyone.
"""
from __future__ import annotations

import json

from .store import EvidenceStore

ENTITY_KINDS = {
    "organization", "facility", "asset", "process", "chemical", "product", "service", "technology",
    "permit", "incident", "inspection", "enforcement_action", "hazard", "control",
    "vulnerability", "recall",
}
# Things identified elsewhere and referenced by id, not minted here.
REF_KINDS = {"provision", "activity", "jurisdiction", "literal"}

# predicate -> (allowed subject kinds, allowed object kinds)
PREDICATES: dict[str, tuple[set[str], set[str]]] = {
    "OPERATES":             ({"organization"}, {"facility", "asset"}),
    "LOCATED_IN":           ({"facility", "asset"}, {"jurisdiction"}),
    "PERFORMS_ACTIVITY":    ({"organization", "facility"}, {"activity"}),
    "HAS_PROCESS":          ({"facility"}, {"process"}),
    "HANDLES":              ({"process", "facility"}, {"chemical", "product"}),
    "USES_TECHNOLOGY":      ({"facility", "process", "asset"}, {"technology"}),
    "SUPPLIES":             ({"organization", "facility"}, {"organization", "facility"}),
    "DEPENDS_ON":           ({"facility", "asset", "organization"}, {"facility", "asset", "organization", "service"}),
    "HOLDS_PERMIT":         ({"facility"}, {"permit"}),
    "HAD_INCIDENT":         ({"facility", "asset"}, {"incident"}),
    "INSPECTED_BY":         ({"facility"}, {"inspection"}),
    "NAMED_IN":             ({"facility", "organization"}, {"enforcement_action", "recall"}),  # neutral: says nothing of outcome
    "ALLEGED_IN":           ({"facility", "organization"}, {"enforcement_action"}),  # an allegation only
    "FOUND_IN":             ({"facility", "organization"}, {"inspection", "enforcement_action"}),  # a finding
    "DISPOSED_AS":          ({"enforcement_action"}, {"literal"}),                   # a final outcome
    "AFFECTS":              ({"vulnerability"}, {"product", "technology"}),          # as the source lists it; not a finding about any system
    "PRODUCED_BY":          ({"product"}, {"organization"}),
    "CONTROL_ADDRESSES":    ({"control"}, {"hazard"}),
    "SAME_AS":              (ENTITY_KINDS, ENTITY_KINDS),                            # an identity claim, reviewed like any other
    "RELEVANT_TO_ACTIVITY": ({"provision"}, {"activity"}),                           # relevance, never applicability
}
# Judgements only a person may propose; software may not generate them.
HUMAN_ONLY = {"RELEVANT_TO_ACTIVITY", "SAME_AS"}
STATUSES = ("candidate", "reviewed", "approved", "rejected")
MAX_DEPTH, MAX_EDGES = 3, 500


class GraphError(ValueError):
    pass


def ref(kind: str, value: str) -> str:
    """Reference to something identified elsewhere, e.g. ref('provision', '/us/cfr/t40/pt68')."""
    if kind not in REF_KINDS:
        raise GraphError(f"unknown reference kind {kind!r}")
    return f"{kind}:{value}"


def kind_of(store: EvidenceStore, node: str) -> str:
    if node.startswith("ent-"):
        ent = store.entity(node)
        if ent is None:
            raise GraphError(f"unknown entity {node}")
        return ent["kind"]
    kind = node.split(":", 1)[0]
    if kind not in REF_KINDS or ":" not in node:
        raise GraphError(f"{node!r} is neither an entity id nor a typed reference")
    return kind


def propose_edge(store: EvidenceStore, subject: str, predicate: str, object: str, *, source_id: str,
                 artifact_id: str, evidence: str, observed_at: str, jurisdiction: str, method: str,
                 created_by: str, valid_from: str | None = None, valid_to: str | None = None) -> str:
    """Record a candidate edge after checking it against the vocabulary."""
    if predicate not in PREDICATES:
        raise GraphError(f"unknown predicate {predicate!r}")
    subjects, objects = PREDICATES[predicate]
    sk, ok = kind_of(store, subject), kind_of(store, object)
    if sk not in subjects or ok not in objects:
        raise GraphError(f"{predicate} does not connect {sk} to {ok}")
    if predicate in HUMAN_ONLY and method != "human":
        raise GraphError(f"{predicate} is a judgement only a person may propose (method must be 'human')")
    return store.propose(kind="edge", subject=subject, predicate=predicate, object=object, source_id=source_id,
                         artifact_id=artifact_id, evidence=evidence, observed_at=observed_at,
                         jurisdiction=jurisdiction, method=method, created_by=created_by,
                         valid_from=valid_from, valid_to=valid_to)


def propose_fact(store: EvidenceStore, entity_id: str, key: str, value, **provenance) -> str:
    """Record a candidate dated fact about an entity (quantity, role, type ...)."""
    if store.entity(entity_id) is None:
        raise GraphError(f"unknown entity {entity_id}")
    return store.propose(kind="fact", subject=entity_id, predicate=key, object=json.dumps(value, sort_keys=True),
                         **provenance)


def _row(r) -> dict:
    return {"assertion_id": r["assertion_id"], "subject": r["subject"], "predicate": r["predicate"],
            "object": r["object"], "status": r["status"], "source_id": r["source_id"],
            "artifact_id": r["artifact_id"], "evidence": r["evidence"], "observed_at": r["observed_at"],
            "valid_from": r["valid_from"], "valid_to": r["valid_to"], "method": r["method"]}


def neighborhood(store: EvidenceStore, start: str, depth: int = 1, statuses=("reviewed", "approved"),
                 limit: int = 100) -> dict:
    """Bounded traversal from one node. Every edge comes back with its citation and status.

    By default only reviewed or approved edges are followed; pass
    statuses=STATUSES to include candidates, which stay labelled as such.
    """
    if not 1 <= depth <= MAX_DEPTH:
        raise GraphError(f"depth must be 1..{MAX_DEPTH}")
    if not 1 <= limit <= MAX_EDGES:
        raise GraphError(f"limit must be 1..{MAX_EDGES}")
    bad = set(statuses) - set(STATUSES)
    if bad:
        raise GraphError(f"unknown status {sorted(bad)}")
    marks = ",".join("?" * len(statuses))
    seen_nodes, frontier, edges, truncated = {start}, [start], {}, False
    for _ in range(depth):
        nxt = []
        for node in frontier:
            rows = store.db.execute(
                f"SELECT a.*, s.status FROM assertion a JOIN assertion_status s USING (assertion_id) "
                f"WHERE a.kind = 'edge' AND (a.subject = ? OR a.object = ?) AND s.status IN ({marks}) "
                f"ORDER BY a.assertion_id", (node, node, *statuses))
            for r in rows:
                if r["assertion_id"] in edges:
                    continue
                if len(edges) >= limit:
                    truncated = True
                    break
                edges[r["assertion_id"]] = _row(r)
                other = r["object"] if r["subject"] == node else r["subject"]
                if other not in seen_nodes:
                    seen_nodes.add(other)
                    nxt.append(other)
        frontier = nxt
    nodes = []
    for n in sorted(seen_nodes):
        ent = store.entity(n) if n.startswith("ent-") else None
        nodes.append({"id": n, "kind": ent["kind"] if ent else n.split(":", 1)[0],
                      "label": ent["label"] if ent else n.split(":", 1)[-1],
                      "external_id": f"{ent['namespace']}:{ent['external_id']}" if ent else None})
    return {"start": start, "depth": depth, "statuses": list(statuses), "nodes": nodes,
            "edges": sorted(edges.values(), key=lambda e: e["assertion_id"]), "truncated": truncated,
            "note": "Edges are sourced assertions with their own review status. "
                    "No edge states that a rule applies to an entity."}


def facts_for(store: EvidenceStore, entity_id: str, statuses=("reviewed", "approved")) -> list:
    """Facts about an entity as assess.Fact records, for the assessment engine."""
    from .assess import Fact
    marks = ",".join("?" * len(statuses))
    rows = store.db.execute(
        f"SELECT a.* FROM assertion a JOIN assertion_status s USING (assertion_id) "
        f"WHERE a.kind = 'fact' AND a.subject = ? AND s.status IN ({marks}) ORDER BY a.assertion_id",
        (entity_id, *statuses))
    return [Fact(key=r["predicate"], value=json.loads(r["object"]), source_id=r["source_id"],
                 observed_at=r["observed_at"], valid_from=r["valid_from"], valid_to=r["valid_to"]) for r in rows]

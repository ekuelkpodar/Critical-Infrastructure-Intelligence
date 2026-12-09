"""Universal industrial ontology, with extensions owned by sector and engine modules.

The core vocabulary is what every sector shares: who operates what, where,
with which processes, materials, permits, events and dependencies. A module
may add entity kinds and predicates of its own, and may widen a core
predicate to reach its own kinds. It may not redefine or narrow anything it
does not own, so a statement written against the core means the same thing
in every sector.

Nothing in the vocabulary says a rule applies to anyone.
"""
from __future__ import annotations

from dataclasses import dataclass, field

CORE = "core"

CORE_KINDS = frozenset({
    "organization", "facility", "asset", "process", "chemical", "product", "service", "technology",
    "permit", "incident", "inspection", "enforcement_action", "hazard", "control",
})
# Things identified elsewhere and referenced by id, not minted here.
REF_KINDS = frozenset({"provision", "activity", "jurisdiction", "literal"})

# predicate -> (allowed subject kinds, allowed object kinds)
CORE_PREDICATES: dict[str, tuple[frozenset, frozenset]] = {k: (frozenset(s), frozenset(o)) for k, (s, o) in {
    "OPERATES":             ({"organization"}, {"facility", "asset"}),
    "LOCATED_IN":           ({"facility", "asset"}, {"jurisdiction"}),
    "PERFORMS_ACTIVITY":    ({"organization", "facility"}, {"activity"}),
    "HAS_PROCESS":          ({"facility"}, {"process"}),
    "HANDLES":              ({"process", "facility"}, {"chemical", "product"}),
    "USES_TECHNOLOGY":      ({"facility", "process", "asset"}, {"technology"}),
    "SUPPLIES":             ({"organization", "facility"}, {"organization", "facility"}),
    "PRODUCED_BY":          ({"product"}, {"organization"}),
    "DEPENDS_ON":           ({"facility", "asset", "organization"}, {"facility", "asset", "organization", "service"}),
    "HOLDS_PERMIT":         ({"facility"}, {"permit"}),
    "HAD_INCIDENT":         ({"facility", "asset"}, {"incident"}),
    "INSPECTED_BY":         ({"facility"}, {"inspection"}),
    "NAMED_IN":             ({"facility", "organization"}, {"enforcement_action"}),  # neutral: says nothing of outcome
    "ALLEGED_IN":           ({"facility", "organization"}, {"enforcement_action"}),  # an allegation only
    "FOUND_IN":             ({"facility", "organization"}, {"inspection", "enforcement_action"}),  # a finding
    "DISPOSED_AS":          ({"enforcement_action"}, {"literal"}),                   # a final outcome
    "CONTROL_ADDRESSES":    ({"control"}, {"hazard"}),
    "SAME_AS":              (CORE_KINDS, CORE_KINDS),                                # an identity claim, reviewed like any other
    "RELEVANT_TO_ACTIVITY": ({"provision"}, {"activity"}),                           # relevance, never applicability
}.items()}
# Judgements only a person may propose; software may not generate them. No module may change this.
HUMAN_ONLY = frozenset({"RELEVANT_TO_ACTIVITY", "SAME_AS"})


class OntologyError(ValueError):
    pass


@dataclass(frozen=True)
class Extension:
    """What one module adds. `widen` lets a core predicate reach the module's own kinds, nothing else."""
    kinds: frozenset = frozenset()
    predicates: dict = field(default_factory=dict)   # name -> (subject kinds, object kinds)
    widen: dict = field(default_factory=dict)        # core predicate -> (extra subject kinds, extra object kinds)


class Ontology:
    def __init__(self):
        self.kinds: dict[str, str] = {k: CORE for k in CORE_KINDS}                 # kind -> owner
        self.predicates: dict[str, tuple[set, set]] = {k: (set(s), set(o)) for k, (s, o) in CORE_PREDICATES.items()}
        self.predicate_owner: dict[str, str] = {k: CORE for k in CORE_PREDICATES}
        self.extensions: dict[str, Extension] = {}

    def register(self, owner: str, ext: Extension) -> None:
        if owner == CORE or not owner:
            raise OntologyError("an extension needs an owner other than the core")
        if owner in self.extensions:
            if self.extensions[owner] == ext:
                return                                   # registering the same thing twice changes nothing
            raise OntologyError(f"{owner} has already registered a different extension")
        problems = []
        for k in ext.kinds:
            if k in self.kinds or k in REF_KINDS:
                problems.append(f"kind {k!r} already belongs to {self.kinds.get(k, 'the reference kinds')}")
        known = set(self.kinds) | set(ext.kinds)
        for name, (subj, obj) in ext.predicates.items():
            if name in self.predicates:
                problems.append(f"predicate {name!r} already belongs to {self.predicate_owner[name]}")
            if not subj or not obj or not set(subj) <= known or not set(obj) <= known | REF_KINDS:
                problems.append(f"predicate {name!r} uses a kind nobody has defined")
        for name, (subj, obj) in ext.widen.items():
            if self.predicate_owner.get(name) != CORE:
                problems.append(f"only a core predicate can be widened, not {name!r}")
            elif name in HUMAN_ONLY:
                problems.append(f"{name!r} is a human judgement and cannot be widened")
            elif not (set(subj) | set(obj)) <= set(ext.kinds):
                problems.append(f"{name!r} may only be widened to kinds {owner} itself defines")
        if problems:
            raise OntologyError(f"{owner}: " + "; ".join(sorted(problems)))
        for k in ext.kinds:
            self.kinds[k] = owner
        for name, (subj, obj) in ext.predicates.items():
            self.predicates[name] = (set(subj), set(obj))
            self.predicate_owner[name] = owner
        for name, (subj, obj) in ext.widen.items():
            self.predicates[name][0].update(subj)
            self.predicates[name][1].update(obj)
        self.extensions[owner] = ext

    def describe(self) -> dict:
        return {"kinds": dict(sorted(self.kinds.items())), "reference_kinds": sorted(REF_KINDS),
                "predicates": {n: {"owner": self.predicate_owner[n], "subjects": sorted(s), "objects": sorted(o),
                                   "human_only": n in HUMAN_ONLY} for n, (s, o) in sorted(self.predicates.items())}}


ACTIVE = Ontology()

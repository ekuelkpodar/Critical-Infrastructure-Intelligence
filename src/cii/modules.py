"""The standard interface a sector or engine module implements, and the registry of them.

A module is the unit that can be developed, tested and deployed on its own.
It declares what it adds; it never reaches into another module. Everything
else (store, review, graph, collection, planner, coverage, API) is shared.

    sector module  serves one or more of the 16 sectors (chem, health, energy ...)
    engine module  a capability every sector can use (defensive cyber ...)

A module contributes:
  * an ontology extension (kinds and predicates of its own),
  * dataset bindings: how a source's records become entities and candidate
    assertions, and how they are identified and dated,
  * record schemas other code may validate against.
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from typing import Callable

from .ontology import ACTIVE, Extension

INTERFACE_VERSION = "1"
# Built-in modules. Third-party modules will arrive by entry point; none exist yet.
BUILTIN = ("cii.sectors.chem", "cii.sectors.health", "cii.sectors.energy", "cii.engines.cyber")


@dataclass(frozen=True)
class DatasetBinding:
    """How one source's normalized records are identified, dated, summarised and loaded."""
    source_id: str
    record_id: Callable[[dict], str]
    subject: Callable[[dict], tuple]                 # (kind, namespace, external id, label) of the record's main entity
    load: Callable                                   # load(rec, mint, edge, fact): propose candidates for one record
    date_field: str
    date_means: str
    caveat: str
    show: tuple = ()                                 # fields listed in a changes report
    not_compared: tuple = ()                         # fields left out on purpose (never loaded, never diffed)
    artifact_index: Callable[[dict], int] = lambda rec: 0   # which response a record came from, when several
    date_of: Callable | None = None                  # reads a record's date when the source's format needs it
    locator: str = ""                                # one target of the source only; "" binds the source's other targets


@dataclass(frozen=True)
class Module:
    module_id: str
    kind: str                                        # "sector" or "engine"
    version: str
    summary: str
    sector_ids: tuple = ()                           # the taxonomy sectors a sector module serves
    ontology: Extension = field(default_factory=Extension)
    datasets: tuple = ()                             # DatasetBinding
    schemas: dict = field(default_factory=dict)      # name -> pydantic model
    interface: str = INTERFACE_VERSION

    def describe(self) -> dict:
        return {"module_id": self.module_id, "kind": self.kind, "version": self.version,
                "interface": self.interface, "summary": self.summary, "sector_ids": list(self.sector_ids),
                "adds_kinds": sorted(self.ontology.kinds), "adds_predicates": sorted(self.ontology.predicates),
                "widens": sorted(self.ontology.widen), "datasets": sorted({b.source_id for b in self.datasets}),
                "schemas": sorted(self.schemas)}


class ModuleError(ValueError):
    pass


_modules: dict[str, Module] = {}
_bindings: dict[tuple[str, str], tuple[str, DatasetBinding]] = {}
_loaded = False


def register(module: Module) -> Module:
    if module.interface != INTERFACE_VERSION:
        raise ModuleError(f"{module.module_id} implements interface {module.interface}, not {INTERFACE_VERSION}")
    if module.kind not in ("sector", "engine"):
        raise ModuleError(f"{module.module_id}: kind must be 'sector' or 'engine'")
    if module.kind == "sector" and not module.sector_ids:
        raise ModuleError(f"sector module {module.module_id} serves no sector")
    if module.kind == "engine" and module.sector_ids:
        raise ModuleError(f"engine module {module.module_id} must not claim sectors")
    if _modules.get(module.module_id) is module:
        return module
    if module.module_id in _modules:
        raise ModuleError(f"module id {module.module_id!r} is already registered")
    for other in _modules.values():
        clash = set(other.sector_ids) & set(module.sector_ids)
        if clash:
            raise ModuleError(f"sector {sorted(clash)} is already served by {other.module_id}")
    for b in module.datasets:
        owner = next((m for (src, loc), (m, _) in _bindings.items() if src == b.source_id), None)
        if owner is not None and owner != module.module_id:
            # One canonical owner per data domain.
            raise ModuleError(f"source {b.source_id!r} is already bound by {owner}")
    keys = [(b.source_id, b.locator) for b in module.datasets]
    if len(set(keys)) != len(keys):
        raise ModuleError(f"{module.module_id} binds the same source and target twice")
    ACTIVE.register(module.module_id, module.ontology)
    _modules[module.module_id] = module
    for b in module.datasets:
        _bindings[(b.source_id, b.locator)] = (module.module_id, b)
    return module


def load_all() -> dict[str, Module]:
    """Import every built-in module once. Importing a module registers it."""
    global _loaded
    if not _loaded:
        for name in BUILTIN:
            importlib.import_module(name)
        _loaded = True
    return dict(_modules)


def binding(source_id: str, locator: str = "") -> DatasetBinding | None:
    """The binding for one target of a source: its own if it has one, else the source's general one."""
    load_all()
    found = _bindings.get((source_id, locator)) or _bindings.get((source_id, ""))
    return found[1] if found else None


def for_sector(sector_id: str) -> Module | None:
    return next((m for m in load_all().values() if sector_id in m.sector_ids), None)


def check(catalog) -> list[str]:
    """Problems between the registered modules and the catalog. Empty means consistent."""
    problems = []
    for m in load_all().values():
        for sid in m.sector_ids:
            if sid not in catalog.sectors:
                problems.append(f"{m.module_id} serves unknown sector {sid!r}")
        for b in m.datasets:
            if b.source_id not in catalog.sources:
                problems.append(f"{m.module_id} binds unknown source {b.source_id!r}")
    return problems

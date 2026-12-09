# Dependency graph and boundaries

Lower layers never import higher ones. `tests/test_architecture.py` reads
every source file and fails if this is broken or if a new file belongs to no
layer.

```mermaid
flowchart TB
  subgraph APP["application (per-sector deployments are scoped instances of these)"]
    cli; api; dashboard; evaluate; status
  end
  subgraph MOD["modules (never import each other)"]
    chem["sectors/chem"]; health["sectors/health"]; energy["sectors/energy"]; cyber["engines/cyber"]
  end
  subgraph INT["integration"]
    regkg; collect; adapters; datasets; changes
  end
  subgraph EVI["evidence"]
    store; assess; graph; query; modules["modules (interface + registry)"]
  end
  subgraph CAT["catalog"]
    catalog; planner; coverage
  end
  subgraph FND["foundation"]
    models; raw; ontology
  end
  APP --> MOD --> INT --> EVI --> CAT --> FND
  regkg -. "read-only, pinned commit" .-> RegKG[("RegKG repository: canonical law")]
  collect -. "https, allowlisted hosts, approved sources only" .-> SRC[("public sources")]
```

## Layers

| Layer | Modules | May import |
| --- | --- | --- |
| foundation | `models`, `raw`, `ontology` | standard library, pydantic |
| catalog | `catalog`, `planner`, `coverage` | foundation |
| evidence | `store`, `assess`, `graph`, `modules`, `query` | catalog and below |
| integration | `regkg`, `collect`, `adapters`, `datasets`, `changes` | evidence and below |
| modules | `sectors/*`, `engines/*` (`chem` shim) | integration and below; **never another module** |
| application | `api`, `dashboard`, `cli`, `evaluate`, `status` | everything below |

Two deferred imports exist on purpose and are the only upward references:
the registry (`modules.load_all`) imports the built-in module list, and
`graph` asks the registry to load before checking an edge. They are inside
functions, so no lower layer depends on a higher one at import time.

## Ownership (one canonical owner per data domain)

| Domain | Owner | Others get it by |
| --- | --- | --- |
| Legal text, versions, legal candidates | RegKG repository | `cii.regkg`, read-only, at a recorded commit |
| Sector ids and labels | `data/taxonomy.yaml` (ADR 0001) | `catalog` |
| Source registry and rights decisions | `data/sources.yaml`, decided by the owner | `catalog` |
| Core vocabulary | `cii.ontology` | import |
| `vulnerability`, `AFFECTS`; CISA KEV records | `engines/cyber` | registry |
| `recall`; openFDA records | `engines/recalls` (moved from `sectors/health` 2026-12-09) | registry |
| `fuel`, `USES_FUEL`; EIA records | `sectors/energy` | registry |
| Facility record schema | `sectors/chem` | registry (`schemas`) |
| Raw fetched bytes | `raw` store (content-addressed, immutable) | sha256 |
| Assertions and review history | `store` (append-only) | assertion id |

## External packages

Runtime: `pydantic`, `PyYAML`. Everything else is the standard library
(`sqlite3`, `urllib`, `http.server`). No external repository's code is
vendored.

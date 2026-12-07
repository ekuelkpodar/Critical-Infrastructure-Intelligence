# ADR 0003: One modular monorepo, sector and engine modules on a shared core

Status: accepted (2026-12-07). Supersedes nothing; extends ADR 0001 and 0002.

## Context

The platform is to become the shared intelligence infrastructure for 16
sector applications. The repository already has a working core (catalog,
planner, coverage, evidence store with review, graph, collection, changes
report, API) with 121 passing tests, and one sector prototype. The risk is
either rebuilding it or letting 16 sector projects drift apart.

## Decision

1. **One repository, one installable core, many modules.** A *sector module*
   serves one or more of the 16 sectors. An *engine module* is a capability
   every sector can use. Both implement the same interface
   (`cii.modules.Module`, interface version 1).
2. **A module adds; it never reaches sideways.** It may contribute an
   ontology extension, dataset bindings and record schemas. It may import the
   core. It may not import another module or the application layer. A test
   enforces this.
3. **One universal ontology with owned extensions** (`cii.ontology`). Core
   terms mean the same in every sector. A module may add kinds and
   predicates and may widen a core predicate to its own kinds; it may not
   redefine, narrow, or touch the human-only judgements.
4. **One canonical owner per data domain.** Law: RegKG. Each dataset source:
   exactly one module's binding (registration refuses a second). Each
   sector: exactly one module. Sector identifiers stay those of ADR 0001.
5. **Sector applications are deployments of the same code, scoped.**
   `cii serve --sector chem` serves only that sector; out-of-scope sectors
   answer exactly like unknown ones. No per-sector fork, no microservice per
   sector. A process boundary is added only where isolation requires it
   (a tenant's private data) or load proves it.
6. **External repositories are integrated, not copied**: through a pinned
   version and a narrow reader or client, as RegKG already is (a checkout at
   a recorded commit, read-only). No external repository's code is vendored.
7. **Unchanged rules**: public and permitted sources only; a person approves
   each source; nothing is auto-approved; unknown stays unknown; relevance is
   never applicability.

## Alternatives rejected

- **16 repositories or services**: duplicates the store, review and
  provenance rules sixteen times; cross-sector questions become integration
  projects.
- **A plugin system with entry points now**: there is no third-party module
  to load. The registry imports a fixed list; entry points can replace that
  list later without changing the interface.
- **Moving every file into `core/` and `engines/` packages now**: a rename
  of working code with no behaviour gained. Layering is enforced by test on
  the current layout; files move only when a module boundary needs it.

## Consequences

- Adding a sector is: a profile (exists for all 16), a module file, tests.
- The vocabulary is now data with owners; `/v2/ontology` shows who owns what.
- Scoping the API by sector is not tenant isolation. Authentication,
  authorization and tenant isolation do not exist yet and are a precondition
  for any non-loopback deployment (see BACKLOG).
- Entities and assertions in one store are not partitioned by sector; a
  sector deployment that must not see another sector's evidence needs its
  own store file. That is how isolation is done today: by file.

## Validation done before expanding

Chemical (reference), Healthcare and Energy modules and one engine (cyber)
run on the same core with no core change specific to any of them, and all
earlier tests pass. See `tests/test_architecture.py`.

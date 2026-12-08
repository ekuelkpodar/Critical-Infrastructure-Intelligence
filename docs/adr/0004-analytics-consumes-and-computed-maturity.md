# ADR 0004: Sector analytics, consumed engine sources, and computed maturity

Status: accepted (2026-12-08). Extends ADR 0003; changes none of it.

## Context

ADR 0003 gave every module three things to contribute: an ontology
extension, dataset bindings and record schemas. Building the fourth sector
(Information Technology) showed three gaps.

1. IT's public record is the vulnerability data the cyber engine already
   owns. Under "one owner per source" IT cannot bind it, and under "a module
   never reaches sideways" it cannot import the engine. There was no way for
   a sector to say "my intelligence rests on that engine's data".
2. A sector had no way to state its own questions. Anything sector-specific
   had to be typed by hand as a `cii find` command.
3. Whether a sector was "done" lived in prose, which drifts.

## Decision

1. `Module.consumes`: the sources an engine owns that a sector relies on.
   The registry checks that each is bound by an engine (never by another
   sector) and is listed in the sector's own profile. An engine cannot
   consume.
2. `Module.analytics`: named questions, each a stored query (`Analytic`:
   kind, conditions, steps to follow, what to count, the sources it rests
   on, and a caveat). The shared query layer runs them, limited to those
   sources, so a module computes nothing itself and every answer carries
   citations. A caveat is required.
3. Product maturity (M0 to M7) and capability flags are worked out by
   `cii.status` from the registry, the catalog, the gold set and, when
   given, a raw store and an evidence store. Nothing declares a level.
   `docs/SECTOR_MATRIX.md` is generated and a test fails if it drifts.
4. The interface version stays "1". Both new fields default to empty, so a
   module written before them is unchanged and still valid.
5. `query.find` takes an optional source scope. A sector application's
   `/v2/find` is limited to the sources its profiles list. Before this, a
   server scoped to one sector answered `/v2/find` from every source in the
   store.

## Consequences

- A sector can be useful without owning data, and cannot pretend to own it.
- Analytics are data, so the API can list them, the dashboard can render
  them, and a test can run every one.
- M6 and M7 cannot be met today, by construction: they need a reviewer and
  security work that do not exist. The matrix will say so until they do.
- Source scope is a filter on evidence, not a security boundary. Tenant
  isolation is still not built (BACKLOG P3).

## Not decided here

EPA's FRS and ECHO files describe facilities of every kind, and the Water
sector's profile lists both, but the Chemical module binds them. Whether
they move to a shared environmental engine is BACKLOG A1 and needs its own
ADR, because it changes which module owns stored evidence.

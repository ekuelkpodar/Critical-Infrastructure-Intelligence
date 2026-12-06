# ADR 0001: 16-sector taxonomy and canonical targets

Status: accepted (2026-12-06)

## Context

The platform must organize sources and legal targets by the 16 CISA critical
infrastructure sectors without building 16 separate applications, and must
stay compatible with RegKG's existing 50-industry catalog.

## Decision

- **Stable IDs.** Each sector has a short permanent `sector_id` (`chem`,
  `water`, ...). Labels, numbers and aliases may change; IDs may not. No
  label or alias may resolve to two sectors; validation rejects collisions.
- **Sectors are an organizing taxonomy.** An entity can belong to several.
  Membership is never evidence that a rule applies.
- **One canonical target per artifact.** `targets.yaml` holds each CFR part or
  dataset once, keyed by `(source_id, locator)`. Profiles reference targets;
  they never redefine them. The planner therefore fetches a shared artifact
  once and reports which sectors need it.
- **Two separate review states.** A target has its own status (is this the
  right instrument?), and each profile link has a `relevance` status (has a
  person reviewed its relevance to this sector?). A link cannot be marked
  reviewed while its target is unverified.
- **Sources are promoted, not assumed.** A source stays `candidate` until its
  hosts, access class and rights are confirmed; the model refuses promotion
  otherwise.
- **Jurisdiction layers are reported separately.** Layers with no selected
  targets appear with a zero denominator and `not_selected`, rather than
  being folded into a federal percentage.

## Legacy 50-industry catalog

Not yet mapped: RegKG was not available when this was written. The intended
attachment is additive: a mapping file of `legacy_industry_id -> [sector_id]`
(many-to-many), with legacy IDs preserved unchanged and legacy targets
resolved to the same canonical `(source, locator)` keys so no statute or
document is duplicated.

## Consequences

- Adding a sector-specific target is a one-line profile change if the target
  already exists.
- Target IDs for CFR material encode title and part, which are citations
  rather than mutable labels; a redesignated part needs a new target and an
  explicit link to the old one.

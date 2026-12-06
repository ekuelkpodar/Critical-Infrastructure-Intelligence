# ADR 0002: RegKG is the canonical legal store; this platform reads it

Status: accepted (2026-12-06). Decided by the project owner: "shared store".

## Decision

- **One legal store.** RegKG's canonical SQLite store and raw store are the
  only place legal text, provisions, versions, amendment links and legal
  assertions live. This repository never copies legal text and builds no
  second eCFR or Federal Register pipeline. CFR ingestion stays RegKG's
  `add-part`.
- **Read-only access.** `cii.regkg` opens the store with `mode=ro` and reads
  a checkout's committed records. It runs no RegKG migration and writes
  nothing. Only counts leave the store; unapproved assertions never do.
- **Shared identity.** A CFR target here resolves to RegKG's citation-derived
  id (`/us/cfr/t40/pt68`). Sources carry `regkg_source_id`. RegKG's 50
  industry ids are referenced, never re-minted, in `industry_map.yaml`.
- **Sector and operational records stay here.** Sectors, profiles, datasets,
  facilities, dependencies and their assertions are in this repository's own
  evidence store, pointing at RegKG ids. They can be joined to RegKG with
  SQLite `ATTACH`, read-only.

## Why not write sector tables into RegKG's database file

RegKG's store is rebuilt from raw artifacts and verified against committed
manifests; its rules forbid opening it with other code that might migrate
it. A second writer would put that at risk. Keeping two files with one
identity scheme gives a single source of legal truth without that risk.

## Consequences

- Coverage for CFR targets comes from RegKG's committed evidence and follows
  its rule: on file with all companion records is `complete` at L3, and
  software never awards more than L3.
- Operational datasets (EPA, EIA, CMS and so on) have no home in RegKG and
  need adapters here.
- The 22 CFR targets RegKG does not hold need the owner to run `add-part` in
  RegKG; this repository will not fetch them.
- If RegKG's schema changes, `store_counts` is the only code here to update.

## Review with one person

Both systems require a reviewer independent of the proposer, and an approver
independent of the reviewer. The project currently has one person. The rules
are kept as they are:

- Software-proposed assertions can be marked `reviewed` by the owner.
- Nothing can reach `approved` until a second person exists.
- Assertions the owner writes by hand stay `candidate`.

Product surfaces should therefore show `reviewed` items labelled "reviewed by
one person, not independently approved", and never label anything approved.

# RegKG baseline (roadmap Phase 0)

Audit of `ekuelkpodar/Regulatory-Intelligence-Knowledge-Graph`, read-only,
first on 2026-12-06 at commit `ce2d478` and repeated on 2026-12-07 at the
commit below. Everything here was observed at that commit.

## Pin

| | |
| --- | --- |
| Commit | `dcb9b0362a3855b3a9ec520ae0b3bd4d559602dc` (2026-12-07) |
| Branch | `claude/serene-dijkstra-seew05` (default) |

## Tests at the pin

| Command | Result |
| --- | --- |
| `python scripts/test.py` | OK |
| `python -m pytest` | 1236 passed, 16 skipped in 52.87s |

The skipped tests were not run here.

## Counts: documented versus committed

| Item | README / CLAUDE.md say | Observed at the pin |
| --- | --- | --- |
| Industry profiles | 50 | 50 |
| `industry-plan --dry-run --all` | 195 references, 168 jobs | 195 references, 168 jobs, 36 unresolved targets |
| Plan job states | all 168 held | 168 succeeded |
| CFR parts with a committed manifest | 168 in 24 titles | 168 in 24 titles |
| Records per part | five | 168 each of manifest, links, candidates, retrieval baseline, FR text |
| Sections | 18,141 | 18,141 |
| Appendices | 435 | 435 |
| Observed section versions | 27,649 | 27,649 |
| Snapshots | 8,614 | 8,614 |
| Pattern-matched candidates | 69,667 | 69,667 |
| Federal Register text records | 4,559 (3,622 distinct) | 4,559 (3,622 distinct) |
| Reviewed or approved assertions | none | none on file; the store itself is not in the repository |

The headline figures now agree with the committed records. RegKG's
twenty-third session loaded every remaining catalog part and updated the
prose (its ADR 0024). Four README passages still described the earlier
14-part corpus; they are corrected on RegKG branch
`claude/readme-corpus-refresh` (commit `da7f6e5`, documentation only, not
merged). The roadmap PDF still repeats the 14-part figures.

Change since the first audit (`ce2d478`): 147 parts became 168, the one
partial part is complete, and candidates rose from 65,044 to 69,667.

## What is and is not in the repository

- Committed: manifests, link proposals, candidates, retrieval baselines and
  Federal Register text records per part. Hashes, URLs, dates, offsets and
  counts; **no legal text**.
- Not committed: the canonical store and raw artifacts (`var/all`,
  git-ignored). They exist only where RegKG was run. This platform can
  therefore read *what is held* from a checkout, but can read provisions and
  assertions only when given a path to a store file.

## Source-rights inventory

RegKG's registry records rights as `assumed_public_unconfirmed` or
`unverified` and rate policy as `unverified` for all 32 sources. No source's
terms have been read by a person in either repository.

## Constraints inherited from RegKG

These are RegKG's own standing rules and bind anything that shares its store:

- A profile is a discovery scope; never feed a catalog to the applicability
  engine or create an assertion from one in code.
- Coverage counts explicitly selected part-level targets; unknown numbers are
  null; software awards maturity no higher than L3.
- A job is keyed by source, target, scope and adapter version, never by
  industry or sector.
- Do not ingest further parts without the owner asking; `add-part --live` is
  the only ingestion path, one part at a time.
- Never approve, decide or fill in a review on a person's behalf.
- Open the store only with current RegKG code; do not copy rows between stores.

## How this repository lines up

| | |
| --- | --- |
| CFR targets here | 45 |
| Already held by RegKG | 23 at the pin; 44 on RegKG branch `claude/add-cii-targets` (pull request 9, not merged) |
| Not held | 22 at the pin; 1 on that branch: 41 CFR 102-74, whose hyphenated part number RegKG refuses |
| Source ids shared with RegKG's registry | 25, all resolve |
| RegKG industries mapped to sectors | 40 of 50; 10 have no sector candidate; Dams has no industry |

On 2026-12-07 the owner asked for the 22 to be added and loaded. 21 were:
RegKG's records for them are on that branch (3,355 unreviewed candidates),
loaded in a temporary store, so their text is not in the owner's main store
until `add-part` is run there. 15 CFR 7 turned out to be reserved; the
target here now points at its successor, 15 CFR 791.

Reproduce with `cii regkg-status --regkg <checkout>` and `cii legacy-map --regkg <checkout>`.

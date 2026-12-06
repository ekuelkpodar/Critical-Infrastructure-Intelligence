# RegKG baseline (roadmap Phase 0)

Audit of `ekuelkpodar/Regulatory-Intelligence-Knowledge-Graph`, read-only, on
2026-12-06. Everything below was observed at the pinned commit; nothing in
RegKG was changed.

## Pin

| | |
| --- | --- |
| Commit | `ce2d478f6a5e04f3a364c73171a8b44063dd4fb3` (2026-12-06T06:57:16Z) |
| Branch | `claude/serene-dijkstra-seew05` (default) |
| Clone | shallow, depth 1 |

## Tests at the pin

| Command | Result |
| --- | --- |
| `python scripts/test.py` | 3 tests, OK |
| `python -m pytest` | 1141 passed, 16 skipped in 44.17s |

The skipped tests include the browser checks, whose Playwright browsers are
not all available in this environment. They were not run.

## Counts: documented versus committed

| Item | README / CLAUDE.md say | Observed at the pin |
| --- | --- | --- |
| Industry profiles | 50 | 50 |
| Authorities | 83 | 83 |
| Registered sources | 32, 4 with adapters | 32, 4 with adapters |
| `industry-plan --dry-run --all` | 195 references, 168 jobs | 195 references, 168 jobs, 36 unresolved targets |
| Plan job states | 14 parts held | **146 succeeded, 1 partial, 21 planned** |
| CFR parts with a committed manifest | 14 | **147** |
| Sections | 718 | **16,722** |
| Appendices | 7 | **369** |
| Observed section versions | 980 | **24,868** |
| Pattern-matched candidates | 3,122 | **65,044** |
| Reviewed or approved assertions | none | none on file; the store itself is not in the repository |

**The README and CLAUDE.md are stale.** The last commits loaded about 133
more parts ("Add the records of further catalog parts as they finish
loading") without updating the prose. The roadmap PDF repeats the stale
14-part figures. Use the committed records, not the README, for any baseline.

One part is `partial`: it has a manifest but lacks one companion record
(146 Federal Register text records for 147 manifests).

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
| Already held by RegKG | 23 |
| Not held | 22 (listed by `cii regkg-status`) |
| Source ids shared with RegKG's registry | 25, all resolve |
| RegKG industries mapped to sectors | 40 of 50; 10 have no sector candidate; Dams has no industry |

Reproduce with `cii regkg-status --regkg <checkout>` and `cii legacy-map --regkg <checkout>`.

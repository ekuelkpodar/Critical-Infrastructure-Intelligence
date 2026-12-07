# Test strategy and acceptance criteria

## Strategy

| Kind | What it protects | Where |
| --- | --- | --- |
| Regression | Everything that worked keeps working | the whole suite; it must pass before and after every change |
| Catalog and identity | Exactly 16 sectors, stable ids, no alias collision, no duplicate canonical target | `test_catalog.py` |
| Determinism | Same input, same plan hash; a dry run opens no socket and writes nothing | `test_planner.py` |
| Evidence rules | Append-only; proposer, reviewer and approver are distinct; nothing self-approves | `test_coverage_store.py`, `test_changes_review.py` |
| Honesty | Unknown stays unknown; missing values are not zeros; "not looked at" is null, not empty | `test_assess.py`, `test_datasets.py`, `test_architecture.py` |
| Collection safety | https only, allowlist on every hop, caps, no retry on 4xx, keys never recorded | `test_collect.py`, `test_adapters.py` |
| Module contract | Interface version, one owner per sector and per source, extension rules | `test_architecture.py` |
| Layering | No import from a higher layer; modules never import each other | `test_architecture.py` |
| Sector isolation in the API | A scoped deployment answers 404 for other sectors | `test_architecture.py` |
| Integration with RegKG | Reader matches a real checkout | `test_regkg.py` (runs when `CII_REGKG_DIR` is set) |

Rules for tests:

- Fixtures are synthetic and say so in their content. No real record, key or
  personal data is committed.
- No test uses the network. Live runs are done by hand, recorded in
  `docs/source-review`, and never required for the suite.
- A count that tracks a fact (sources approved, modules registered) is
  asserted exactly, so a change to the fact is a deliberate edit.
- A new module must come with: a synthetic fixture, a load test, a reload
  test (nothing proposed twice), and a refusal test for malformed input.

Not covered yet: load and performance, concurrency (the store has one
writer), browser tests of the coverage page, security testing of an
authenticated API (none exists), evaluation against a gold set (none exists).

## Acceptance criteria

Measured on 2026-12-07 at this commit.

| # | Criterion | Target | Today |
| --- | --- | --- | --- |
| A1 | Regression suite | 100% pass on Python 3.11 and 3.13 | 141 passed, 1 skipped locally (3.13) |
| A2 | Stable sector ids | 16, unchanged from ADR 0001 | 16, unchanged |
| A3 | Existing CLI commands still present | all | all 15, plus `modules` |
| A4 | Reference sectors on the shared core | chem, health, energy with zero sector-specific branches in core files | 3 modules; core has none |
| A5 | Upward imports at module level | 0 | 0 (test) |
| A6 | Module-to-module imports | 0 | 0 (test) |
| A7 | Ontology terms with exactly one owner | 100% | 100% (17 kinds, 21 predicates) |
| A8 | Sources bound by more than one module | 0 | 0 (registration refuses) |
| A9 | Reload of already-loaded real data proposes | 0 assertions | 0 (KEV 1,814 and openFDA 300 records skipped) |
| A10 | Assertions without source, artifact and evidence | 0 | 0 (the store refuses them) |
| A11 | Assertions approved without three distinct people | 0 | 0 (none approved at all) |
| A12 | Datasets fetched from an unapproved source | 0 | 0 (the collector refuses) |
| A13 | Reference sectors with real data loaded | 3 of 3 | **2 of 3** (health, chem). Chem holds a pilot sample of FRS facility identities only. Energy: no key |
| A14 | Documents that contradict the code | 0 known | 0 known after the audit's nine corrections |
| A15 | API endpoints reachable without authentication off-loopback | 0 | 0 (the server refuses to bind off loopback; there is no authentication) |
| A16 | Tenant isolation test | passes | **does not exist** |
| A17 | Evaluation benchmark in CI | runs | **does not exist** |
| A18 | External repositories integrated through a pinned interface | each one audited first | 1 (RegKG); others not audited |

Expansion to all 16 sectors should wait for A13 to reach 3 of 3, because two
of the three reference modules have not yet met real data.

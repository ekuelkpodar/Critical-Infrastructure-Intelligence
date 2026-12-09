# Test strategy and acceptance criteria

## Strategy

| Kind | What it protects | Where |
| --- | --- | --- |
| Regression | Everything that worked keeps working | the whole suite; it must pass before and after every change |
| Catalog and identity | Exactly 16 sectors, stable ids, no alias collision, no duplicate canonical target | `test_catalog.py` |
| Determinism | Same input, same plan hash; a dry run opens no socket and writes nothing | `test_planner.py` |
| Evidence rules | Append-only; proposer, reviewer and approver are distinct; nothing self-approves | `test_coverage_store.py`, `test_changes_review.py` |
| Honesty | Unknown stays unknown; missing values are not zeros; "not looked at" is null, not empty | `test_assess.py`, `test_datasets.py`, `test_architecture.py` |
| Collection safety | https only, allowlist on every hop, caps, no retry on 4xx, keys never recorded; a request body passes every same gate, is at most 4,096 bytes, is never sent with a key, is recorded beside the answer, and its redirect is never followed | `test_collect.py`, `test_adapters.py` |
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
authenticated API (none exists), evaluation against a reviewed gold set over
real data (only a synthetic one exists).

## Evaluation

`cii evaluate` builds a store from the synthetic fixtures through the real
collector and loaders, then asks the questions in `eval/gold.yaml` twice: in
the default view (reviewed evidence only) and in the candidate view. It
reports answers that are correct, wrong, or wrongly "unknown"; cases where
it must say "unknown" and does, or answers without evidence; whether each
cited artifact exists and still verifies, whether the assertion repeats
what the record says, and whether the cited fragment carries the answer;
and any default-view answer resting on unreviewed evidence. Anything short
of a full score exits non-zero.

`cii evaluate --audit --db ... --raw ...` re-checks every assertion in a
real store against the artifact it cites. It shows that what was written
matches what was fetched. It does not show the source is right, and it is
not a review. A fragment whose keys are not record fields (a record hash,
for instance) is only checked for pointing at a record that exists.

The gold set's answers are known because its corpus is hand-written. It
guards against regressions; it is not a benchmark of real-world accuracy.

## Acceptance criteria

Measured on 2026-12-07 at this commit.

| # | Criterion | Target | Today |
| --- | --- | --- | --- |
| A1 | Regression suite | 100% pass on Python 3.11 and 3.13 | 210 passed, 1 skipped locally (3.13), 2026-12-08 |
| A2 | Stable sector ids | 16, unchanged from ADR 0001 | 16, unchanged |
| A3 | Existing CLI commands still present | all | all 15, plus `modules`, `evaluate`, `find`, `status`, `analytics` |
| A4 | Reference sectors on the shared core | chem, health, energy with zero sector-specific branches in core files | 4 sector modules (it added); core has none |
| A5 | Upward imports at module level | 0 | 0 (test) |
| A6 | Module-to-module imports, including nested packages, absolute imports and names given to `importlib` | 0 | 0 (test; the check is itself tested against 13 ways of cheating) |
| A6a | Sector matrix document equals what the code computes | identical | identical (test) |
| A6b | Every declared analytic runs, names its sources and carries a caveat | 100% | 14 of 14 (test) |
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
| A17 | Evaluation benchmark in CI | runs | **runs on a synthetic gold set** (28 questions, all pass). No reviewed gold set over real data |
| A18 | External repositories integrated through a pinned interface | each one audited first | 1 (RegKG); others not audited |

Expansion to all 16 sectors should wait for A13 to reach 3 of 3, because two
of the three reference modules have not yet met real data.

---
id: decision-124
title: >-
  CI runs the unit tests in two shards per Python version and checks their
  coverage together
date: '2026-12-16T16:27:42Z'
status: accepted
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
With pytest-xdist (PLMCP-128) the unit tests took 14 to 16 minutes in one job per Python version: 55 minutes of test time on four busy CPUs of a hosted runner, balanced, so more workers on the same runner cannot help. The owner asked on 2026-12-16 for faster checks and to carry the work through.
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
- The jobs `tests (<python>, K/2)` run every second unit test each (`just test-shard K/2`, `--unit-shard`, scripts/ci_scope.py `split`); a test's `xdist_group`, and every module with a snapshot file (syrupy would count its snapshots as unused in the other shard), keeps to one shard. Each uploads its coverage data.
- The required job `check (<python>)` runs the static gates in the meantime, then combines the coverage of both shards of its version (`just cov-combine`) and applies the same gates as `just cov-diff`: 95 % overall and 100 % of the changed lines. Missing coverage of a shard fails it.
- The required checks stay `check (3.14)`, `check (3.15)` and `audit`; `just check` locally still runs the whole suite in one process tree. decision-122 applies to the shards too: a pull request without code runs none.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- A pull request with code waits about the time of one shard plus the combine (expected 9 to 10 minutes instead of 15 to 17); four test jobs instead of two run per push.
- A shard's own failure shows on the `tests` job and on the `check` of its version only.
- The shard count is 2 in the matrix, the `cov-combine` call and its test; raising it changes all three.
<!-- SECTION:CONSEQUENCES:END -->

## Enforcement

- `tests/quality/test_unit_shards.py` (marker decision-124): the split, both shards per version, `check` needs `tests`, runs when a shard failed and combines two shards.
- `tests/quality/test_ci_scope.py` (decision-122): the scope step in both jobs.

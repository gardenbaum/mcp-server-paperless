---
id: PLMCP-128
title: Run the unit tests in parallel and skip them for PRs without code
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-16T14:45:05Z'
updated_date: '2026-12-16T15:36:17Z'
labels:
  - ci
dependencies: []
ordinal: 119000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
PR checks take ~32 min, 25-31 of them the 15k unit tests on one core of a 4-core runner (measured 2026-12-16). Run pytest with pytest-xdist in CI and just check; make the real-child rendering memory test robust under parallel load; optionally skip tests for PRs that change no code (pending Fabian's decision).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 CI check jobs and just check run the tests with pytest-xdist, coverage and diff-cover unchanged
- [ ] #2 The full suite passes in parallel without flaky failures
- [ ] #3 CI time of check (3.14) measured before and after in the PR
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Add pytest-xdist as dev dependency; -n auto with --dist loadgroup? keep worksteal.
2. just test and CI cov-diff run in parallel; verify coverage.xml and syrupy.
3. Investigate the crashed-vs-memory failure of test_the_real_child_stops_at_its_memory under load.
4. After decision: in-job path filter for PRs without code.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Measured 2026-12-16: check (3.14) 32 min, of it cov-diff (pytest serial) 25-31 min; lint..secrets under 1 min. Local container (4 CPUs): serial ~40 min, -n 4 ~17 min.
Found while parallelising: test_the_real_child_stops_at_its_memory (assemble, overview) answered crashed instead of memory under CPU load (4 of 60 locally): a child already above its memory could hit RLIMIT_AS in PDFium (SIGTRAP, exit -5) before the watchdog thread first looked. guard() now ends such a process with MEMORY_EXIT before the limits; 120/120 memory under load afterwards.
xdist_group keeps the two modules with costly module fixtures (wrong_selection, api_coverage) and the child-memory rendering tests (several GB at once) on one worker each; --dist loadgroup.
Decision-122 (Fabian, 2026-12-16): PRs that change no code run just test-files (tests/quality, decisions, tool reference) instead of cov-diff; all three checks stay required.
<!-- SECTION:NOTES:END -->

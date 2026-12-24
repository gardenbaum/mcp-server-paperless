---
id: PLMCP-129
title: Speed up the slowest unit tests and rebalance the live-suite shards
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T16:09:37Z'
updated_date: '2026-12-16T16:44:01Z'
labels:
  - ci
dependencies: []
ordinal: 120000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
After PLMCP-128 the parallel unit tests take 14-16 min of CPU-bound work on a 4-vCPU runner, and e2e-full waits ~17 min for its slowest shard (817 s where the mean is 551 s) because the shard weights of 2026-11-24 name none of a dozen newer modules. Fabian asked (2026-12-16) to carry this through without asking.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The shard weights and measured seconds are the median of recent e2e-full runs and name every live module
- [x] #2 The slowest unit tests are measured and the biggest ones made cheaper without weakening what they check
- [x] #3 check (3.14) time before and after is recorded
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Measured locally with -n 4 and junit (2026-12-16): 3293 test-seconds (55 CPU-min) over 4 workers, wall 14 min: the parallel run is CPU-bound and balanced. Biggest single item: test_api_coverage derivation 229 s, 136 s of it re-running tests/adapter/test_compressed_streams.py (child processes that measure memory). derive() now leaves that module out; the derived page is unchanged (the docs comparison passes), test_api_coverage 229 s -> ~70 s.
The next biggest (toolset budget worst case 66 s, instance-reader guide 4x35-45 s, shard union 55 s) are exhaustive by design; making them cheaper would check less, so they stay.
Shard weights: median of three e2e-full runs (decision-123); predicted slowest shard 668/587/851 s instead of 817/736/994 s.

CI on PR 238: check (3.14) 13m45s, check (3.15) 16m30s (before 14m54s / 17m12s). Squash-merged.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Shard weights refreshed to the median of three e2e-full runs (decision-123), predicted slowest shard about 2 min shorter; the API-coverage derivation leaves out the memory tests of compressed streams (229 s -> ~70 s, derived page unchanged). The remaining slow tests are exhaustive by design and stay; the next lever is splitting the unit tests over runners (PLMCP-130).
<!-- SECTION:FINAL_SUMMARY:END -->

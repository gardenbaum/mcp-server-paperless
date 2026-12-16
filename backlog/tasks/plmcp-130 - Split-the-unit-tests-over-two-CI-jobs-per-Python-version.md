---
id: PLMCP-130
title: Split the unit tests over two CI jobs per Python version
status: Done
assignee: []
created_date: '2026-12-16T16:34:26Z'
updated_date: '2026-12-16T17:03:18Z'
labels:
  - ci
dependencies: []
ordinal: 120000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
With xdist the unit tests are 55 min of test time on 4 CPUs (14-16 min per check). Two shards per version halve the wait; coverage of both is combined in the required check job (decision-124).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 tests (<python>, K/2) jobs run disjoint halves that together are the whole suite
- [x] #2 check (<python>) combines both coverages and applies the 95 % and diff-cover gates; a failed shard fails it
- [x] #3 check time before and after recorded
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
CI on PR 239 (0ff11fc): tests shards 5-8 min, check (3.14)/(3.15) done 9.5 min after the push (before: 14-17 min; originally 32). Combined coverage identical to a single run (22282 statements, 3 missed, 99 %), diff coverage 100 %. First run failed: syrupy counted snapshots unused whose tests ran in the other shard; modules with a snapshot file now keep to one shard.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The unit tests run in two jobs per Python version (just test-shard K/2, --unit-shard); the required check (<python>) runs the static gates and combines both coverages with the unchanged 95 % and diff-cover gates (decision-124). A pull request with code now waits about 9.5 min instead of 14-17 (32 before PLMCP-128).
<!-- SECTION:FINAL_SUMMARY:END -->

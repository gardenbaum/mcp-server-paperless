---
id: PLMCP-129
title: Speed up the slowest unit tests and rebalance the live-suite shards
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-16T16:09:37Z'
updated_date: '2026-12-16T16:09:54Z'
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
- [ ] #1 The shard weights and measured seconds are the median of recent e2e-full runs and name every live module
- [ ] #2 The slowest unit tests are measured and the biggest ones made cheaper without weakening what they check
- [ ] #3 check (3.14) time before and after is recorded
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

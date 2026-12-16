---
id: PLMCP-130
title: Split the unit tests over two CI jobs per Python version
status: To Do
assignee: []
created_date: '2026-12-16T16:34:26Z'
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
- [ ] #1 tests (<python>, K/2) jobs run disjoint halves that together are the whole suite
- [ ] #2 check (<python>) combines both coverages and applies the 95 % and diff-cover gates; a failed shard fails it
- [ ] #3 check time before and after recorded
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

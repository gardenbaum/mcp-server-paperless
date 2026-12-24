---
id: PLMCP-143
title: Review the stale mutation equivalents
status: To Do
assignee: []
created_date: '2026-12-24T16:19:54Z'
labels: []
dependencies:
  - PLMCP-142
priority: medium
type: chore
ordinal: 131000
workflow_history:
  - at: '2026-12-24T16:19:55Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The first full mutation run since late November (PLMCP-142, run 51595398102) scores 94.5 % but ends with exit 4: 124 of the 237 entries of mutation-equivalents.toml are stale (the mutant was killed, renumbered or its function changed). Each needs a fresh review: drop entries whose mutant is now killed or gone, re-confirm survivors whose function changed with mutmut show and the new function hash, or drop them.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every entry of mutation-equivalents.toml names a mutant that survives with the function hash it was reviewed with
- [ ] #2 A dispatched Mutation testing run ends green
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

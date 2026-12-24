---
id: PLMCP-143
title: Review the stale mutation equivalents
status: Done
assignee:
  - '@claude'
created_date: '2026-12-24T16:19:54Z'
updated_date: '2026-12-24T19:30:21Z'
field_updated_at:
  status: '2026-12-24T19:30:21.677Z'
  assignee: '2026-12-24T16:41:17.426Z'
  content: '2026-12-24T19:30:21.677Z'
labels: []
dependencies:
  - PLMCP-142
priority: medium
type: chore
ordinal: 131000
workflow_history:
  - at: '2026-12-24T16:19:55Z'
    status: To Do
  - at: '2026-12-24T16:41:17Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T16:41:18Z'
    checked: {ac: [1], dod: [1, 3]}
  - at: '2026-12-24T19:30:21Z'
    from: In Progress
    status: Done
    checked: {ac: [2], dod: [2, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The first full mutation run since late November (PLMCP-142, run 51595398102) scores 94.5 % but ends with exit 4: 124 of the 237 entries of mutation-equivalents.toml are stale (the mutant was killed, renumbered or its function changed). Each needs a fresh review: drop entries whose mutant is now killed or gone, re-confirm survivors whose function changed with mutmut show and the new function hash, or drop them.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every entry of mutation-equivalents.toml names a mutant that survives with the function hash it was reviewed with
- [x] #2 A dispatched Mutation testing run ends green
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [x] #1 Tests written first (red, then green) at every test level the change touches
- [x] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [x] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Classify the 124 stale entries with the results and function hashes of run 51595398102.
2. Drop entries whose mutant is now killed or whose function is gone.
3. For survivors whose function changed, compare mutmut show with the reviewed reason: same mutation, new hash; other mutation (renumbered), drop.
4. Re-score the run's results locally, then dispatch Mutation testing on the branch.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Run 51595398102 left 124 of 237 entries stale. 47 name a mutant that is now killed and 18 a function that no longer exists: dropped. 59 still survive in a changed function: mutmut show on a freshly generated mutants/ (main 640207b) shows the mutation the reason describes for 56 of them (cast() type arguments, HTTP method and header case in httpx2, defaults of lookups that always hold the key, ...): kept with the new function hash. 3 were renumbered onto a different mutation and are dropped: WorkflowService._setting__mutmut_12 (hint text case), _action_setting__mutmut_12 (`(spec.email) or True`) and _show__mutmut_18 (`isinstance(s, int) or True`); they now count as survivors. Re-scoring the run's results with the file: 94.7 % (169 equivalents, 2 294 survivors), exit 0, no stale entries. Mutants of the same kinds under new ids were not added: they count against the score, which stays well above the gate. Removing an entry never raises the score; no gate, threshold or decision changes.

Run 51627054724 on 9a449f5 ended green: 94.7 % (gate 80 %: passed), 169 equivalents, no stale entries. Full just check ran as the required CI checks (green).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
mutation-equivalents.toml reviewed after a month without a mutation run: 68 stale entries dropped (killed, gone or renumbered), 56 re-confirmed with their new function hash. The weekly run ends green again at 94.7 %.
<!-- SECTION:FINAL_SUMMARY:END -->

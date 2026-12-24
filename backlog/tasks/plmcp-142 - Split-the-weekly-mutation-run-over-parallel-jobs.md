---
id: PLMCP-142
title: Split the weekly mutation run over parallel jobs
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-24T01:10:37Z'
updated_date: '2026-12-24T02:38:30Z'
field_updated_at:
  status: '2026-12-24T01:10:41.392Z'
  content: '2026-12-24T02:38:30.168Z'
labels: []
dependencies:
  - PLMCP-141
decisions:
  - decision-13
priority: high
type: chore
ordinal: 130000
workflow_history:
  - at: '2026-12-24T01:10:40Z'
    status: To Do
  - at: '2026-12-24T01:10:41Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T01:30:55Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
With PLMCP-141 the weekly mutation run gets past its baseline and no longer kills the runner, but one job scores only about 36 700 of 43 125 mutants in the 345 minutes a hosted job may run (the slowest mutants come last). The gate (decision-13) therefore still never reports a score.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 scheduled_jobs.py assigns every mutated module of services/ and paperless/ to exactly one of N shards, balanced by source size
- [ ] #2 mutation.yml runs the shards as parallel jobs and a final job scores their combined results against the unchanged 80 % gate and the equivalents file
- [ ] #3 A dispatched run reports a score for all 43 125 mutants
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
1. scheduled_jobs.py mutation-shard --index K --total N [--files]: greedy by size over source_paths modules, prints mutmut globs or file paths (tests first).
2. just mutation-shard K N: mutmut run on the globs, drop metas of other files.
3. mutation.yml: matrix of 6 shards uploading metas + mutmut-stats.json, final job merging them and running the existing score.
4. Dispatch and record the score.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
mutation-shard in scripts/scheduled_jobs.py (greedy by bytes, 6 shards of about 242 kB each), just mutation-shard / mutation-score, mutation.yml with a shard matrix and a scoring job that merges the shards metas. Tests first: 6 new tests red, then green.

First sharded run (e066634): shards 1, 3 and 4 stopped in mutmut "Running clean tests" with pytest exit 4 (usage error): with a selection mutmut runs the recorded tests by node id in a further pytest session of the same process. Collecting twice in one process showed 8 ids that change: test_a_blank_text_is_no_filter used ids=ascii, whose backslash pytest escapes again in each session. Plain ids now; a quality test collects the mutation test set twice in one process and fails on any changed id (red with the old ids).
<!-- SECTION:NOTES:END -->

---
id: PLMCP-142
title: Split the weekly mutation run over parallel jobs
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-24T01:10:37Z'
updated_date: '2026-12-24T13:31:33Z'
field_updated_at:
  status: '2026-12-24T01:10:41.392Z'
  content: '2026-12-24T13:31:33.989Z'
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
  - at: '2026-12-24T08:30:34Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
With PLMCP-141 the weekly mutation run gets past its baseline and no longer kills the runner, but one job scores only about 36 700 of 43 125 mutants in the 345 minutes a hosted job may run (the slowest mutants come last). The gate (decision-13) therefore still never reports a score.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 scheduled_jobs.py gives every mutant of services/ and paperless/ to exactly one of N shards, spreading the mutants of each function over all shards
- [ ] #2 mutation.yml runs the shards as parallel jobs and a final job merges and scores their combined results against the unchanged 80 % gate and the equivalents file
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
1. scheduled_jobs.py mutation-shard --index K --total N prints the mutmut glob of shard K: the mutants whose number ends in its digits (N divides 10). mutation-merge joins the shards' meta files (tests first).
2. just mutation-shard K: mutmut run on that glob.
3. mutation.yml: matrix of 10 shards uploading metas + mutmut-stats.json, final job merging them (mutation-merge) and running the existing score.
4. Dispatch and record the score.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
mutation-shard in scripts/scheduled_jobs.py (greedy by bytes, 6 shards of about 242 kB each), just mutation-shard / mutation-score, mutation.yml with a shard matrix and a scoring job that merges the shards metas. Tests first: 6 new tests red, then green.

First sharded run (e066634): shards 1, 3 and 4 stopped in mutmut "Running clean tests" with pytest exit 4 (usage error): with a selection mutmut runs the recorded tests by node id in a further pytest session of the same process. Collecting twice in one process showed 8 ids that change: test_a_blank_text_is_no_filter used ids=ascii, whose backslash pytest escapes again in each session. Plain ids now; a quality test collects the mutation test set twice in one process and fails on any changed id (red with the old ids).

Second sharded run (9532fe1, run 51493278720): shards 2, 6 and 1 finished in 2 h 18 min, 3 h 01 min and 3 h 48 min; shards 3, 4 and 5 hit the 345-minute limit. Their meta files show why: the cost is in a few functions whose mutants run most of the suite (the __init__ of PaperlessClient, UploadService, VersionUploadService, FileSink: about 1 350 s of tests each, a surviving or timed-out mutant 30 to 70 min), and the split by module put the modules every test calls (errors, auth, instance, paperless/documents, ...) together. The acceptance criteria changed accordingly: shards now take the mutants by the last digit of their number, so every function's mutants spread over all 10 shards; each shard keeps every module's meta file with results only for its own mutants, and mutation-merge joins them (refusing a mutant two shards ran). The workflow test failed first (6 shards), then passed with 10; the glob and merge tests check the partition and the merge against shard metas. Gate, threshold and equivalents are unchanged.

Third run (6ecda2c, run 51546185784): shards 1, 4, 5 and 8 finished in 1 h 10 min to 2 h 40 min; the other six were still running after 5 h. The cause is mutmut's wall-time limit, (estimated test time + timeout_constant) * timeout_multiplier with the default multiplier 15: the FileSink __init__ mutant 4 (estimate 258 s) timed out after 3 896 s, and a hanging mutant of a 1 400-second test set holds its worker for 5.9 h. pyproject now sets timeout_multiplier 3 and timeout_constant 10 (a hanging mutant of the largest test sets gives up after about 70 min). This is a timeout setting that affects the score: a slow survivor can now count as a timeout, which mutmut scores as killed. Measured survivors took at most 1.7 times their estimate on a loaded runner, so the 3x limit keeps a margin; the gate itself (80 %) and the equivalents are unchanged. Quality test test_a_hanging_mutant_gives_up_its_worker_within_75_minutes failed first with the default, then passed.
<!-- SECTION:NOTES:END -->

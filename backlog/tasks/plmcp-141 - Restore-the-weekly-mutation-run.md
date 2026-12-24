---
id: PLMCP-141
title: Restore the weekly mutation run
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T09:01:55Z'
updated_date: '2026-12-24T16:19:48Z'
field_updated_at:
  status: '2026-12-24T16:19:48.617Z'
  content: '2026-12-24T16:19:48.617Z'
labels: []
dependencies: []
decisions:
  - decision-13
priority: high
type: bug
ordinal: 129000
workflow_history:
  - at: '2026-12-23T09:01:56Z'
    status: To Do
  - at: '2026-12-23T09:03:13Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2]}
  - at: '2026-12-24T16:19:48Z'
    from: In Progress
    status: Done
    checked: {ac: [3], dod: [1, 2, 3, 4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The scheduled Mutation testing workflow has failed every week since late November before scoring a single mutant: mutmut copies only src/, tests/, pyproject.toml and the also_copy entries into mutants/, and tests/test_start.py and tests/test_stdin.py read .github/workflows/ci.yml, which is not copied, so the baseline test run stops with FileNotFoundError. The 80 % mutation gate (decision-13) has therefore not been checked for weeks.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A quality test fails when a test that mutmut runs reads a repository file outside the files mutmut copies
- [x] #2 The mutmut copy set includes every file those tests read, so the baseline run in mutants/ passes
- [x] #3 A dispatched Mutation testing run on the branch gets past the baseline and reports a score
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
1. Quality test: find repository paths that mutation-run tests build from Path(__file__).parents[k] and fail when mutmut does not copy them (red: ci.yml from test_start/test_stdin).
2. Add .github/workflows/ci.yml to [tool.mutmut] also_copy.
3. Dispatch mutation.yml on the branch and check that it scores.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red first: tests/quality/test_mutation_copy.py reported tests/test_start.py and tests/test_stdin.py reading .github/workflows/ci.yml; green after adding it to also_copy. No gate or threshold changed.

First dispatched run (on 79a9e8a) failed in mutmut copy_also_copy_files: a file entry is copied with shutil.copy2 into a directory that must already exist, and mutants/.github/workflows/ did not. The entry is now the directory .github/workflows/, and a second quality test fails when a file entry has no directory copied before it (red with the file entry, green with the directory).

Second dispatched run (f9c26bb) got past the copy and failed the baseline in tests/tools/test_require_dialog.py: its source scan read the mutated copy in mutants/src, where mutants turn confirm=False into True. The scan now drops the function copies mutmut names *__mutmut_N (the original stays as *__mutmut_orig and is still checked); self-tests red first, then green. A local mutmut baseline (13533 passed in mutants/) confirms nothing else stops it.

Third dispatched run (14e85f2) passed the copy and the confirm scan, then stopped in tests/services/test_bulk_selection.py::test_after_a_lost_answer_the_documents_are_read_again: mutmut runs the suite more than once in one process, and the parametrized error instances were shared, so the message the service appends to the raised error appeared twice. Red: running the module twice with pytest.main in one process failed 3 tests; green after making the parameters factories. The same twice-in-one-process run over the whole mutation test set is the check for others.

Fourth dispatched run (99f7e44) passed the baseline and scored mutants, then hit timeout-minutes 150 at 22 472 of 43 125 mutants (21 068 killed, 1 261 survived, 27 timeouts, 116 suspicious). The job timeout goes to 345 minutes (hosted jobs end at 360); a quality test pins it between 330 and 360, red at 150. No gate or threshold changes.

Fifth run (2dbbe99, 345-minute timeout) stopped printing at 22 616 of 43 125 mutants and ended with "The hosted runner lost communication with the server" (the 150-minute run ended at about the same count). Mutants run fastest first, so a mutant around there allocates without end and starves the runner. The mutation step now runs under ulimit -v 4194304 (4 GiB per process); the mutation test set passes under that limit locally (13533 passed, -n 3). A quality test pins the limit (red before).

With PLMCP-142 the dispatched run 51595398102 got past the baseline in every shard and reported a score: 94.5 % (gate 80 %: passed).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The weekly mutation run works again: mutmut copies the workflow files tests read, source scans skip mutmut's mutant copies, shared exception instances became factories, the job has 345 minutes and a bounded address space per process. With PLMCP-142 it reports 94.5 % on all 43 125 mutants.
<!-- SECTION:FINAL_SUMMARY:END -->

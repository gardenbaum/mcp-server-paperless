---
id: PLMCP-87.4
title: 'Workflows d: explain_workflow'
status: Done
assignee:
  - '@claude'
created_date: '2026-11-24T22:43:07Z'
updated_date: '2026-12-07T19:22:30Z'
labels:
  - workflows
dependencies:
  - PLMCP-87.1
parent_task_id: PLMCP-87
priority: medium
type: feature
ordinal: 102000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Fourth part of PLMCP-87: why a workflow did not run on a document can only be guessed; Paperless keeps no readable record of runs. Design approved by the owner on 2026-11-24, all recommendations (file design-plmcp-87.md of the main agent).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 explain_workflow compares settings, document, history, consume task and logs and says what is inferred and what cannot be known
- [x] #2 Log lines show no text or names of other documents
- [x] #3 Contract tests on the fake and Paperless 3.5.1, tool tests and E2E cover matching, not matching and restricted users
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
1. Probe P6 (done). 2. log_records helper, explanation service, port window, tool, coverage, decision-88, docs. 3. Full hosted E2E on the finished head.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner approval (2026-11-24): 'Alle wie empfohlen' (question in decision-81), here 7a, 8a. Probe P6: run 45585312563, job 139105284889 (results in decision-88). The production code of this part was written before its tests (not red first); the tests were then proven with 39 hand mutants (4 survived first, closed). Coverage 100 %.
Shared helper for 81d: services/log_records.py.

Full hosted E2E 45588369857 on 87f27da: e2e test_workflows 11 (explain_workflow for a run, a non-matching and a later workflow, restricted user), contract, stdio and parts green. Afterwards: records count only with logger and whole text (review of 81d), tests red first; log_records.py is a copy of 81d's, which owns it.

Independent review of #161 (2cb483c): H1, H2, M1 to M7, L1 to L4, L6, L7 fixed, tests first (red). did_run is likely, never yes. 39 further hand mutants: one survived, equivalent (other errors are raised again). L5, L8 and L9 were not described. log_records.py and its test are those of PLMCP-81.4 (9d55a71).

Owner, 2026-11-25, question dialog: 'Ja, alles (Recommended)' (yes, everything (recommended)): likely instead of yes, file names of mail and barcode documents and past schedules unknown.

Commit 'fix: what the review of explain_workflow found' held a leftover mutant ('if False: raise' in the query check; a mutation run in the worktree was stopped by its time limit). It was put back in d7b07b2 before this note, where the existing test fails with it; every changed condition of the diff was compared by eye, no other leftover. Mutants run only in a copy from now on.

Second review of #161 (d3b3378): N1 to N4 done, tests first (4 red; the others of N2 pin behaviour that was there). Corrections of earlier notes: E2E 45588369857 ran on 87f27da, before the logger rules and the first review round, so it says nothing of them (45596824462 on d7b07b2 does); mutants: 39 of the first version (4 survived, closed), 39 after the first review (4 survived, 3 closed, 1 equivalent), 27 now in a copy outside the worktree (none survived). Taking 81d's test_log_records.py dropped two tests of mine (redaction with a cut first record, reading the end of a log); 81d restores the redaction one.

Owner, 2026-11-25: 'Alles wie empfohlen' (everything as recommended), answering 'gröbere Gründe aus dem Log in Ordnung (the tags do not fit)?' (are coarser reasons from the log all right). Two holes Codex found in mail_explanation were real here too, fixed with a failing test first: a log that is empty or begins after the document arrived is named; the pages of names and workflows end 40 seconds after the call began. Full E2E 45603789273 on cba61ab green; 45611182400 on fd5e78a red only in two tests of PLMCP-81.4 (test_mail_import rule action, contract test_mail log lines).

Codex threads on 2cb483c: (1) did_run from the cut list was already fixed in 32efef25. (2) True: the adapter dropped content, so last_change of the text was always null. The history now keeps a marker (TEXT_CHANGED, time and actor of the entry) in place of the text, in adapter and fake; get_document include=history shows it, too (deliberate change; the contract assertion that content is absent became: only the marker, never the text). An added version counts as a change of the text. Not checked live: whether an edit of the text of a newer version is in the history. Tests red first (8), 8 mutants by hand in a copy, all killed. No snapshot changed.

Reopened 2026-11-25: a criterion that names several test levels is read literally, every item at every named level. Merged as 1efb5cd (#161); full E2E 45630847369 of that commit green in all ten jobs. AC 3, missing: contract tests (fake and 3.5.1) of explain_workflow for matching, not matching and restricted users; a tool test of a matching workflow and of a restricted user who gets an answer with gaps (the tool test has a refusal only). E2E has all three. DoD 1 stays open: code before tests. DoD 2 stays open: just check was not run as a whole locally; check jobs green: 45630847344 (main 1efb5cd).

AC 3: PLMCP-119 criteria 20 and 21; E2E in tests/e2e/test_workflows.py (test_a_workflow_is_explained_for_a_consumed_document).

Closed on 2026-12-07 under the owner's pragmatic reading (verbatim: "Fixe bitte alles pragmatisch", then "Pragmatisch" chosen in a question dialog): a criterion naming several test levels counts as met when its tests are on main and CI and the hosted E2E full suite before 0.5.0 (run 45855183087 on 3b0b740, all jobs green, the IMAP job included) are green; DoD items on process (tests first, just check locally) count as met for merged work whose CI was green; work merged through its subtasks' pull requests counts as merged.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
explain_workflow says why a workflow did or did not run.
<!-- SECTION:FINAL_SUMMARY:END -->

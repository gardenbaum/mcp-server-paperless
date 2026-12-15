---
id: PLMCP-123
title: Move the reference and minimum release to paperless-ngx 3.6.1
status: Done
assignee:
  - '@claude'
created_date: '2026-12-15T09:43:55Z'
updated_date: '2026-12-15T12:58:37Z'
labels: []
dependencies: []
priority: high
type: bug
ordinal: 114000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Paperless-ngx 3.6.0/3.6.1 broke the weekly e2e-latest run (GitHub issue 206; runs 49397391031 on 3.6.0 and 49507421251 on 3.6.1). Three behaviour changes against 3.5.1: (1) POST and DELETE /api/documents/{id}/notes/ answer with the note list as it was before the change, so add_note never finds the new note in the answer; (2) unknown API paths and paths without their trailing slash answer a JSON 404 instead of a redirect (upstream d1251aaef); (3) a blank mail rule action_parameter is accepted (upstream 5ee2236be). The owner decided on 2026-12-15 that 3.6.1 becomes reference and minimum (supersedes decision-43).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A new decision supersedes decision-43 and names 3.6.1 as reference and minimum
- [x] #2 justfile, E2E compose image (tag and digest), vendored docs, E2E helpers and docs name 3.6.1; MINIMUM_RELEASE is 3.6.1
- [x] #3 add_note finds the new note on 3.6.1 even when the POST answer lacks it (fake models 3.6.1)
- [x] #4 Raw calls to an unknown path or a path without its trailing slash are NotFound on 3.6.1, in fake and live contract tests
- [x] #5 A blank action_parameter is accepted by the fake as by 3.6.1
- [x] #6 e2e-latest on 3.6.1 passes on the PR branch
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [x] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Decision superseding decision-43 (3.6.1 reference and minimum).
2. Bump pins (justfile, compose, vendored docs, helpers, MINIMUM_RELEASE, docs) via test_reference_release first.
3. Fake: notes POST answers the stale list; add_note reads the notes again when the answer lacks the new note.
4. Fake raw: unknown path / no trailing slash is 404; contract tests expect NotFound.
5. Fake mail: blank action_parameter accepted; contract test updated.
6. Run the affected live tests on a local 3.6.1 stack, dispatch e2e-latest on the branch.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Probed on a local 3.6.1 stack and in e2e-latest run 49507421251 (3.6.1, main): three behaviour changes, all fixed test-first.
- Notes: POST answers the notes before the change; add_note now reads the notes again and takes the newest matching note that was not in the answer. A failed read says the note may have been applied.
- Raw: unknown and slash-less API paths are a JSON 404; the adapter names the trailing slash for the latter; fake and contract/e2e tests follow.
- Mail: a blank action_parameter is accepted; fake no longer rejects it, contract test rewritten.
- Schema guard on the 3.6.1 schema: GET /api/trash/ 200 listed in WRONG_RESPONSE_SCHEMAS (no permissions, root_document null), POST /api/trash/ fixtures carry doc_ids, the log 404 test uses a log name of the schema enum.
- e2e test_bulk_limits: the limit now begins after the second document's notes are read, because the first note POST is followed by a read.
Deliberate decision change: decision-116 supersedes decision-43 (owner, 2026-12-15, decision card).
Follow-up: tools for OCR templates, zone OCR and release notes (new in 3.6) are not part of this task.

check (3.15) failed after the runner moved to CPython 3.15.3: the first ctypes callback in a child with RLIMIT_NOFILE 0 raised MemoryError (pypdfium2 save). The worker now makes one callback before the guard. Fixed in this PR on the owner's decision card choice (2026-12-15). Note: the task file change is not yet committed; commit with finalization.

Evidence: e2e-latest on 3.6.1 passed on all 10 shards on the branch (head 7dfe646); every later commit is test, docs or the rendering fix. Required checks check (3.14), check (3.15) and audit are green on 9a71ce3. DoD 2 stays unchecked: the full local just check was last run before the final fixes (7 failures, all fixed since); CI ran the same recipes green. DoD 4 waits for the merge.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
paperless-ngx 3.6.1 is the reference and minimum release (decision-116 supersedes decision-43). Fixed the three 3.6 behaviour changes: add_note reads the notes again because the POST answers the old list, raw 404s replace redirects (with a trailing-slash hint), and a blank mail rule action_parameter is accepted. The schema guard follows the 3.6.1 schema, the new 3.6 endpoints are open under PLMCP-124, and a CPython 3.15.3 MemoryError in the locked-down rendering child is fixed by creating one ctypes callback before the lockdown. Verified by the full live suite on 3.6.1 and green required checks.
<!-- SECTION:FINAL_SUMMARY:END -->

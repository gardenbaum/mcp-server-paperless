---
id: PLMCP-145
title: Move the reference and minimum release to paperless-ngx 3.6.3
status: Done
assignee:
  - '@claude'
created_date: '2026-12-29T08:39:49Z'
updated_date: '2026-12-29T09:21:14Z'
field_updated_at:
  status: '2026-12-29T08:40:34.299Z'
  content: '2026-12-29T09:21:14.102Z'
labels:
  - paperless
  - upstream
dependencies: []
ordinal: 132000
workflow_history:
  - at: '2026-12-29T08:39:49Z'
    status: To Do
  - at: '2026-12-29T08:40:00Z'
    from: To Do
    status: In Progress
  - at: '2026-12-29T08:40:04Z'
    checked: {ac: [1]}
  - at: '2026-12-29T08:40:10Z'
    checked: {ac: [2, 3, 4, 5]}
  - at: '2026-12-29T08:40:21Z'
    checked: {dod: [1, 3]}
  - at: '2026-12-29T08:40:34Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Issue #278: the weekly drift workflow reports that the vendored Paperless reference (3.6.2) differs from the latest 3.x release (3.6.3). Upstream 3.6.3 (v3.6.2..v3.6.3) changes API behaviour the server and its fake model: note authors are hidden (user null) from viewers without auth.view_user unless they wrote the note (#15116); an OCR template created for or handed to another owner by a non-superuser starts disabled, and a shared editor cannot toggle enabled (#15125); search terms that the analyzer splits (ORD-2003) require every part (#15105). Move the pin, the minimum and the vendored docs to 3.6.3 by a decision that supersedes decision-126, and make the fake, adapter and contract tests follow.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 PAPERLESS_VERSION, the E2E compose image (tag and digest), the E2E helpers, MINIMUM_RELEASE, the vendored docs and the user docs name 3.6.3
- [x] #2 A new decision supersedes decision-126
- [x] #3 The fake hides note authors as 3.6.3 does, and the note tools describe a missing author truthfully
- [x] #4 The 3.6.3 OCR template enabled rule is checked against the server: it sets no template owner and the fake has no shared template editors, so nothing changes beyond documenting it in the decision
- [x] #5 just check passes
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [x] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Upstream diff v3.6.2..v3.6.3 read (serialisers.py, search/_fields.py, paperless_mail/mail.py); the generated OpenAPI schema is unchanged, the vendored usage.md changes only in prose. Changes that matter: note authors hidden without view_user (#15116: fake and contract test follow; the existing contract test that expected the admin name for a reader without view_user would have failed live), OCR template enabled rules for other owners and shared editors (#15125: unreachable through the server), split search terms require every part (#15105: the fake already required every word). Mail fixes (UID-less items, NUL in subjects) need nothing.

Deliberate changes: decision-127 supersedes decision-126 (pin and minimum move to 3.6.3). The Note.user field description changes, so the three tool surface snapshots were regenerated on purpose; only that description differs.

Task id: created as PLMCP-144, renumbered to PLMCP-145 because the pypdfium2 task took 144 on another branch at the same time.

DoD #2 and #4 are checked by the PR (required CI checks, squash merge); they stay open in this file because it is committed before the merge.

e2e-latest on this branch (run 52483803742, version 3.6.3): one failure, tests/e2e/test_search.py, an unknown field (nosuchfield:acme) now matches only documents holding every word (#15105), where 3.6.2 matched any; the assertion follows 3.6.3. The query notice ("searched as plain text") stays true. The live contract suite, including the new note author test, passed.

Second e2e-latest run (52487023732): the same test, glued words (acme&&zebra) and an unknown field with a capital (Title:acme) now need every word too. The read-as-text cases are compared as one mapping, so a further difference shows every case at once.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Moves the reference and minimum release to paperless-ngx 3.6.3 (issue #278, decision-127 supersedes decision-126): justfile pin, E2E compose image and digest, E2E helpers, MINIMUM_RELEASE, vendored docs and user docs. The fake hides the author of another user's note from a reader without view_user as 3.6.3 does; a new contract test checks it on fake and live, and the note author description says a missing author can be hidden. Tool surface snapshots regenerated for that description.
<!-- SECTION:FINAL_SUMMARY:END -->

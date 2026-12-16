---
id: PLMCP-126
title: 'Explain mail imports as paperless-ngx 3.6 records them: one record per mail'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T09:52:20Z'
updated_date: '2026-12-16T12:19:18Z'
labels: []
dependencies: []
priority: high
type: bug
ordinal: 117000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The full E2E run 49759328808 before v0.6.0 failed in four IMAP tests (tests/e2e/test_mail_import.py). Since 3.6.0 Paperless queues all parts of a mail (the mail itself and its attachments) as one chord: the rule's action and one SUCCESS record follow once every part is consumed; if a part fails, one FAILED record is written and the action does not run; a mail with nothing to consume gets PROCESSED_WO_CONSUMPTION. Under 3.5.1 the two halves were queued apart with a record and the action each. The explanations of processed mail (refetch outcome) and decision-83 still describe 3.5.1. Owner approved fixing this before v0.6.0 on 2026-12-16 ("Ja, zuerst anpassen").
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The refetch outcome of a record describes the 3.6.1 behaviour for every consumption scope: the rule acts only once every part is consumed
- [x] #2 The IMAP E2E tests describe 3.6.1 and pass in e2e-full.yml
- [x] #3 A new decision records the 3.6.1 behaviour of records; the rules of decision-83 stand (decision-116: 3.6.1 governs)
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [x] #1 Tests written first (red, then green) at every test level the change touches
- [x] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [x] #4 Merged to main through the task's own pull request
- [ ] #5 Tests written first (red, then green) at every test level the change touches
- [ ] #6 just check passes locally and all required CI checks are green on the PR
- [ ] #7 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #8 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Red: service test expects the 3.6.1 text for eml_and_attachments (the rule acts once the mail itself and every file are consumed; a failed part leaves a FAILED record and no action); E2E tests of test_mail_import.py expect one record per mail, a mail without attachments SUCCESS only, a failed file a FAILED record and no flag, and the deletion test takes two records of one mail from two fetches.
2. Green: IMPORTED texts in services/processed_mail.py.
3. decision-118 supersedes decision-83 (same rules, the 3.6.1 record behaviour).
4. just check, PR, reviews, merge; e2e-full.yml on main.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16: Verified against the upstream v3.6.1 source (src/paperless_mail/mail.py): _handle_message queues all consume tasks of a mail in one chord; apply_mail_action writes one SUCCESS record (FAILED if the action fails), error_callback one FAILED record via get_or_create; nothing to consume gives PROCESSED_WO_CONSUMPTION. The decision number is decision-119 (decision-118 was taken by PLMCP-125). Deliberate test changes: four IMAP E2E tests rewritten for one record per mail; the E2E pair-deletion test now takes the one record, since a fetch cannot make a pair on 3.6.1 (pairs stay covered in tests/services/test_processed_mail.py). Local: lint, format, pyright, service tests green; E2E runs on GitHub (e2e-full.yml) after the merge.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Since paperless-ngx 3.6.0 every part of a mail is queued in one chord: one record per mail, and the rule acts only once every part is consumed; a failed part leaves a FAILED record and no action. The refetch outcome text for eml_and_attachments now says so, decision-119 records the 3.6.1 behaviour (decision-83's rules stand), and four IMAP E2E tests describe one record per mail. Verified: red commit first, service tests and CI green on PR 227 (squash 4118741), Codex without findings, and the full E2E run 49788421525 on main a85c5a7 green including e2e-imap.
<!-- SECTION:FINAL_SUMMARY:END -->

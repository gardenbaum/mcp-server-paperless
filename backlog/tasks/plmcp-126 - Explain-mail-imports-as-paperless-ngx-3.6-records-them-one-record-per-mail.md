---
id: PLMCP-126
title: 'Explain mail imports as paperless-ngx 3.6 records them: one record per mail'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-16T09:52:20Z'
updated_date: '2026-12-16T09:52:27Z'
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
- [ ] #1 The refetch outcome of a record describes the 3.6.1 behaviour for every consumption scope: the rule acts only once every part is consumed
- [ ] #2 A new decision supersedes decision-83 with the 3.6.1 behaviour of records
- [ ] #3 The IMAP E2E tests describe 3.6.1 and pass in e2e-full.yml
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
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

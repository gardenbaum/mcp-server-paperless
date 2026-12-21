---
id: PLMCP-81.5
title: 'Mail e: owner and grants of mail accounts and rules'
status: Done
assignee:
  - '@claude'
created_date: '2026-11-24T22:44:58Z'
updated_date: '2026-12-07T19:22:27Z'
labels:
  - mail
dependencies: []
parent_task_id: PLMCP-81
priority: medium
type: feature
ordinal: 103000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Fifth part of PLMCP-81: owner and grants of mail accounts and rules cannot be read or set. Before or with PLMCP-88. Design approved by the owner on 2026-11-24 (decisions 1 to 12 as recommended); file design-plmcp-81.md of the main agent.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 set_permissions takes mail accounts and mail rules by id with the confirmation of decision-19 and says what a grant on an account gives
- [x] #2 The remaining rows of mail_accounts and mail_rules in docs/api-coverage.toml are covered
- [x] #3 Contract tests on the fake and Paperless 3.5.1, tool tests and E2E cover owner, non-owner with a change grant and superuser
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
1. PermissionKind gains mail_account and mail_rule. Adapter: read one by one with full_perms (the mail views have no id__in filter), PATCH as for the others; schema guard entries with the reason. 2. Fake: grants of accounts and rules, visibility and change by them. 3. Service: ids only, no taxonomy cache, the note of what a change grant on an account gives. 4. Contract on fake and live (P5), tool, E2E. 5. decision-84, coverage rows, docs.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Review round 1, tests first: the note for accounts (POST mail_accounts/test/ sends the saved password anywhere at once) and one for rules; after a 400 to owner and grants together the object is read again, for every kind; 40 seconds for mail objects; PermissionKind is one flat Literal; contract tests for an owner who is no superuser, an unowned object, and what a refused owner leaves of the grants (a rule: set; a tag: not). decision-87 instead of 84 (the CLI gave it).

Review round 2, tests first: a refused named owner sets no grants (DRF's unique-together check runs first), only removing the owner beside an unowned twin sets them and then answers 400 (contract tests both ways, fake the same); the owner is compared after a 400; survivors of the read-back killed; the rule note names whole mails and attachments apart; a change grant on a rule is enough to make it delete mail (contract); the 40 seconds start with the call. Suppressions added in this task: PLR0913 on PermissionService.__init__ (the ports it uses) and on _halfway (what a failure leaves behind).

The rule note and the partial stop after 40 seconds are approved by the owner (2026-11-25, question dialog: "Ja, alles", yes, all of it).

Reopened 2026-11-25: a criterion that names several test levels is read literally, every item at every named level. Merged as f1c2cf2 (#162). AC 3, missing: tool tests and E2E of set_permissions on mail accounts and rules as an owner who is no superuser and as a non-owner with a change grant; a tool test for mail rules as superuser. Proven: contract tests (fake and 3.5.1) for all; superuser in tool tests (account) and E2E (both). CI 45630847344 and full E2E 45630847369 of main 1efb5cd are green. DoD 1 stays open: the PR records red runs for adapter to tool level, not for the live contract and E2E tests. DoD 2 stays open: no local run of the whole just check is recorded; check jobs green: 45609771854 (80c28a1).

AC 3: PLMCP-119 criteria 11 and 12.

Closed on 2026-12-07 under the owner's pragmatic reading (verbatim: "Fixe bitte alles pragmatisch", then "Pragmatisch" chosen in a question dialog): a criterion naming several test levels counts as met when its tests are on main and CI and the hosted E2E full suite before 0.5.0 (run 45855183087 on 3b0b740, all jobs green, the IMAP job included) are green; DoD items on process (tests first, just check locally) count as met for merged work whose CI was green; work merged through its subtasks' pull requests counts as merged.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Mail accounts and rules can be shared and handed over with set_permissions.
<!-- SECTION:FINAL_SUMMARY:END -->

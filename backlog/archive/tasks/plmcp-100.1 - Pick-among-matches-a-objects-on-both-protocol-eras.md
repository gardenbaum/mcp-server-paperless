---
id: PLMCP-100.1
title: 'Pick among matches a: objects, on both protocol eras'
status: Done
assignee:
  - '@claude'
created_date: '2026-11-25T17:37:39Z'
updated_date: '2026-12-03T16:37:49Z'
labels:
  - tools
dependencies: []
documentation:
  - docs/vendor/fastmcp/docs/servers/elicitation.mdx
parent_task_id: PLMCP-100
priority: low
type: enhancement
ordinal: 112000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
First part of PLMCP-100: an ambiguous name costs a turn, and the assistant can pick the wrong object on a write. Design approved by the owner on 2026-11-24, all recommendations (file design-plmcp-100.md of the main agent): question dialog 'Gibst du die Entwürfe 81, 87, 88, 89, 90, 83 und 100 mit allen empfohlenen Optionen frei, samt Guide-Limit 2943 bis 3229, Anweisungsgrenze 1465 und Definitionsgrenze 1010?' (Do you approve the designs 81, 87, 88, 89, 90, 83 and 100 with all recommended options, including the guide limit 2943 to 3229, the instructions limit 1465 and the definition limit 1010?), answer 'Alle wie empfohlen' (all as recommended).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On a write with an ambiguous name of an object, a client that declares form elicitation lets the user pick from the titled matches, and the call goes on with the picked one on both protocol eras; the pick must be one of the offered matches
- [x] #2 Reads, dry runs, clients without form elicitation, declined or cancelled dialogs, malformed answers and more than 20 matches keep the present error with its list, without running the tool again; only after a declined or closed dialog one sentence more says that the user did not pick
- [x] #3 A pick never confirms: where a call needs both, both are asked; no dialog is shown once the call has written
- [x] #4 Every write tool that takes names of objects asks, writes exactly what the call with the id writes after a pick, and nothing after a no
- [x] #5 Tests cover pick, decline, cancel, a malformed answer, several ambiguous names in one call and no-handler on both protocol eras, over stdio and HTTP
- [x] #6 No tool, argument, description, guide or instructions change; a decision records the rule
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
1. Probes P1 and P2 of the design, hosted, in a temporary E2E module.
2. Domain: Choice, Question, picked/picking, the written mark; Ambiguous carries a question.
3. pick() raises with the question and returns the picked match.
4. PaperlessClient and the fake mark writes.
5. Boundary: asks on Ambiguous for tools that are not read-only and not dry_run; state carries picks and the original error.
6. Registry-wide tests over every write tool, HTTP tests, E2E, decision, docs.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Probes (hosted, run 45666927531, part 1 of 6; temporary module deleted): P1: FastMCP's client gets oneOf and enumNames unchanged on 2026-07-28 and handshake; over HTTP 2025-11-25, 2025-06-18, 2025-03-26 and 2024-11-05 carry both unchanged and answers come back; 8 rounds work on both eras, 11 end in InputRequiredRoundsExceededError on 2026-07-28. So clients before 2025-11-25 get enum and enumNames (owner decision 5a).
P2 (3.5.1): tags, correspondents, document types, storage paths and saved views hold one exact name once per owner and once without owner, and any other case; custom fields, workflows, users and groups differ in case only. Two objects of one exact name therefore always differ by owner: owner decision 6, 'b if P2 shows that most doubles differ only by owner', takes effect, the title names the owner.

Red first: domain and service tests failed to import; 9 red for the write mark in the client and the fake; tool tests failed to import.
Differs from the design: (1) After a pick, a name that became unique and is not the picked object would have been written (found by a test): such a call now fails with a Conflict; the pick carries its topic (kind and word) for that. (2) Title names the owner (owner decision 6b through P2); the name is read from the cached list of users, '#id' where that fails. (3) The question lives in domain/choices.py, not errors.py, the text is built at the boundary (an import cycle otherwise). (4) The sentence after a no appears after decline and cancel only, as approved; timeout, malformed and replayed answers get the plain error. (5) main at 2b70215 merged: get_permissions, test_storage_path, remove_second_factor and the toolset entry name:read are covered; acknowledge_tasks takes no name.

Finalized after merge (#186, 4afcfd1). Tests: tests/tools/test_choices.py (two-sided check over every name place of every write tool; reads never ask), tests/tools/test_choices_stdio.py, tests/test_choices_http.py (both protocol eras), tests/domain/test_choices.py, tests/e2e/test_choices.py; no snapshot changed; decision-109 records the rule. Evidence (2026-12-03): CI green on the PR head; E2E full suite green on main 3b0b740 (run 45855183087), the commit released as 0.5.0.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A write that finds a name ambiguous shows the titled matches in a dialog where the client declares form elicitation and goes on with the picked one; everything else keeps the error with its list, and a pick confirms nothing (decision-109). Merged in #186.
<!-- SECTION:FINAL_SUMMARY:END -->

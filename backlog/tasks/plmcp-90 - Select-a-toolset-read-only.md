---
id: PLMCP-90
title: Select a toolset read-only
status: Done
assignee: []
created_date: '2026-11-23T12:22:04Z'
updated_date: '2026-12-08T09:05:51Z'
labels: []
dependencies: []
priority: medium
type: feature
ordinal: 70400
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Read-only mode applies to the whole server, so reading mail rules, workflows, views or tasks means either offering their write tools too or giving up every write. Split from PLMCP-81. Requested by the owner on 2026-11-23.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The operator can select a toolset read-only (per toolset); no write tool of it is then offered
- [x] #2 Server-wide read-only mode still wins, and a misspelt selection stops the server as today
- [ ] #3 stdio, HTTP, the plugin and the container are covered, and what PLMCP-82 tells the assistant is right
- [x] #4 A decision records the setting and how it extends decisions 4 and 6
- [x] #5 Contract tests on the fake and Paperless 3.5.1, tool tests and E2E cover mixed selections, prompts that need a hidden tool (decision-20) and the error messages
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [x] #1 Tests written first (red, then green) at every test level the change touches
- [x] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [x] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Closed under the owner's pragmatic reading (2026-12-07/08): the work is split into PLMCP-90.1 (server, selection, decision; merged), 90.2 (plugin; PR 198) and 90.3, all Done. AC 1, 2 and 4 are met by 90.1; AC 5 by 90.1 and the tests of PLMCP-120. AC 3 stays unticked on purpose, like AC 3 of 90.1: stdio, HTTP, the plugin and the container are covered, but the part of what the assistant is told that would name hidden tools in writing tools, results and confirmation texts is not built (owner decision on PLMCP-90.3, 2026-12-07).
<!-- SECTION:NOTES:END -->

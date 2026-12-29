---
id: PLMCP-146
title: Release v0.6.3
status: Done
assignee:
  - '@claude'
created_date: '2026-12-29T10:11:10Z'
updated_date: '2026-12-29T11:04:43Z'
field_updated_at:
  status: '2026-12-29T11:04:43.994Z'
  content: '2026-12-29T11:04:43.994Z'
labels:
  - release
dependencies: []
ordinal: 133000
workflow_history:
  - at: '2026-12-29T10:11:10Z'
    status: To Do
  - at: '2026-12-29T10:11:14Z'
    from: To Do
    status: In Progress
  - at: '2026-12-29T11:04:43Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Release after v0.6.2: paperless-ngx 3.6.3 as reference and minimum (#281, PLMCP-145; 3.6.2 in #260), pypdfium2 5.16.1 (#280), FastMCP 4.2.11 and mcp 2.4.1 (#283). Notes in docs/releases/v0.6.3.md; e2e-full on the commit, then release.yml (decision-121).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/releases/v0.6.3.md is on main
- [x] #2 e2e-full.yml passed on the release commit
- [x] #3 release.yml tagged v0.6.3 and created the GitHub Release; PyPI, image and registry workflows passed
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Notes merged in #284 (d40f38c). Dependabot group #282 taken in #283 with one test change for mcp 2.4.1. e2e-full run 52500644354 passed on d40f38c (14 jobs). release.yml run 52505987177 tagged v0.6.3 and created the Release; PyPI (52506045645), Image (52506049040), MCP Registry (52506052141) and Plugin pin (52506055717) passed on the first try. plugin-pin.yml opened #285 with auto-merge.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
v0.6.3 released through release.yml: tag, GitHub Release, PyPI, container image and MCP Registry. paperless-ngx 3.6.3 as reference and minimum, pypdfium2 5.16.1, FastMCP 4.2.11 and mcp 2.4.1. Plugin pin follows in #285.
<!-- SECTION:FINAL_SUMMARY:END -->

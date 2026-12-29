---
id: PLMCP-146
title: Release v0.6.3
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-29T10:11:10Z'
updated_date: '2026-12-29T10:11:14Z'
field_updated_at:
  status: '2026-12-29T10:11:14.311Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Release after v0.6.2: paperless-ngx 3.6.3 as reference and minimum (#281, PLMCP-145; 3.6.2 in #260), pypdfium2 5.16.1 (#280), FastMCP 4.2.11 and mcp 2.4.1 (#283). Notes in docs/releases/v0.6.3.md; e2e-full on the commit, then release.yml (decision-121).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/releases/v0.6.3.md is on main
- [ ] #2 e2e-full.yml passed on the release commit
- [ ] #3 release.yml tagged v0.6.3 and created the GitHub Release; PyPI, image and registry workflows passed
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

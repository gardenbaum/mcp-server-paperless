---
id: PLMCP-136
title: Release v0.6.2
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-20T19:44:08Z'
labels:
  - release
dependencies: []
ordinal: 125000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bug-fix release after v0.6.1: custom fields whose select options hold null (#247, PLMCP-135) and access-token verification for Cloudflare Access (#246, PLMCP-134). Notes in docs/releases/v0.6.2.md; e2e-full on the commit, then release.yml (decision-121).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/releases/v0.6.2.md is on main
- [ ] #2 e2e-full.yml passed on the release commit
- [ ] #3 release.yml tagged v0.6.2 and created the GitHub Release; PyPI, image and registry workflows passed
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

---
id: PLMCP-133
title: Release v0.6.1
status: To Do
assignee: []
created_date: '2026-12-16T21:50:41Z'
labels:
  - release
dependencies: []
ordinal: 123000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Maintenance release after v0.6.0: PostgreSQL 18 in the live tests (PLMCP-131), demo recorded with VHS 2 (PLMCP-132), faster CI and the release workflow. Notes in docs/releases/v0.6.1.md; e2e-full on the commit, then release.yml (decision-121).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/releases/v0.6.1.md is on main
- [ ] #2 e2e-full.yml passed on the release commit
- [ ] #3 release.yml tagged v0.6.1 and created the GitHub Release; PyPI, image and registry workflows passed
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

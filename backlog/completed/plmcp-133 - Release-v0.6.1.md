---
id: PLMCP-133
title: Release v0.6.1
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T21:50:41Z'
updated_date: '2026-12-16T23:08:35Z'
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
- [x] #1 docs/releases/v0.6.1.md is on main
- [x] #2 e2e-full.yml passed on the release commit
- [x] #3 release.yml tagged v0.6.1 and created the GitHub Release; PyPI, image and registry workflows passed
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
Notes merged in #243. e2e-full run 49914465135 passed on b5029f8. release.yml run 49927129551 tagged v0.6.1 and created the Release; PyPI, Image and MCP Registry workflows passed, PyPI serves 0.6.1. plugin-pin.yml pushed plugin-pin/v0.6.1 but could not open the PR (Actions may not create PRs); opened as #244.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
v0.6.1 released through release.yml for the first time (decision-121): tag, GitHub Release, PyPI, container image and MCP Registry. Plugin pin follows in #244.
<!-- SECTION:FINAL_SUMMARY:END -->

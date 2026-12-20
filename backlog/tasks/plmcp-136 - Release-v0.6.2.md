---
id: PLMCP-136
title: Release v0.6.2
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T19:44:08Z'
updated_date: '2026-12-20T20:46:11Z'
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
- [x] #1 docs/releases/v0.6.2.md is on main
- [x] #2 e2e-full.yml passed on the release commit
- [x] #3 release.yml tagged v0.6.2 and created the GitHub Release; PyPI, image and registry workflows passed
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
Notes merged in #250. e2e-full run 50672135979 passed on 38d6172. release.yml run 50675470756 tagged v0.6.2 and created the Release; Image passed. The tag's first PyPI run (50675501018) stayed queued without jobs and could not be cancelled; a dispatch of pypi.yml on v0.6.2 (run 50677096434) published 0.6.2. MCP Registry and Plugin pin had timed out waiting for PyPI; re-ran once, Registry passed. plugin-pin.yml pushed plugin-pin/v0.6.2 but could not open the PR; opened as #251.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
v0.6.2 released through release.yml: tag, GitHub Release, PyPI, container image and MCP Registry. Fixes #247 (null select options) and #246 (access-token verification for Cloudflare Access). Plugin pin follows in #251.
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: PLMCP-132
title: Record the README demo with VHS v2
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T21:44:18Z'
updated_date: '2026-12-16T21:44:37Z'
labels:
  - dependencies
  - docs
dependencies: []
ordinal: 122000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Dependabot proposed charmbracelet/vhs v0.12.1 -> v2.0.1 for the demo recorder (#217, closed by decision-120). decision-120 takes a VHS major by hand together with a recording that shows the tape still works. VHS v2 runs the terminal itself instead of ttyd and headless Chrome.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/demo/Dockerfile builds from ghcr.io/charmbracelet/vhs:v2.0.1 pinned by digest
- [x] #2 just demo records docs/demo/demo.gif with the unchanged tape, and the recording shows the whole conversation
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Pin ghcr.io/charmbracelet/vhs:v2.0.1 by its index digest in docs/demo/Dockerfile.
2. Run just demo with the unchanged tape and compare frames of the new GIF with the old one.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Recorded in the cloud container: the recorder needed a local compose override (host network, proxy CA, demo.py passing the proxy env to uvx) that is not committed; the tape and demo.py are unchanged. The new GIF shows the whole conversation (641 frames, 1200x700, first frame shows the banner with the hidden setup line left out, last frame the deleted correspondent); VHS v2 lays out the grid slightly differently (wider left padding). The banner now reads paperless-ngx 3.6.1, the stack the recording ran against.

DoD 1 does not apply (no code, no test level touched); DoD 2 and 4 are the PR's required checks and merge.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The demo recorder moves from VHS v0.12.1 to v2.0.1 (taken by hand under decision-120, Dependabot PR 217). just demo recorded docs/demo/demo.gif with the unchanged tape against paperless-ngx 3.6.1; the frames were checked by eye. No code changes.
<!-- SECTION:FINAL_SUMMARY:END -->

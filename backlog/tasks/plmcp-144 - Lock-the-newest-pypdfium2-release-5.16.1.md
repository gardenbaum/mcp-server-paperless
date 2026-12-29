---
id: PLMCP-144
title: Lock the newest pypdfium2 release (5.16.1)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-29T08:22:32Z'
updated_date: '2026-12-29T08:29:17Z'
field_updated_at:
  status: '2026-12-29T08:29:17.957Z'
  content: '2026-12-29T08:29:17.957Z'
labels: []
dependencies: []
priority: high
type: chore
ordinal: 132000
workflow_history:
  - at: '2026-12-29T08:22:33Z'
    status: In Progress
  - at: '2026-12-29T08:29:17Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3], dod: [3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Issue #279 (renderer-drift workflow, decision-42): pypdfium2 5.15.2 is locked, 5.16.1 is the newest release. pypdfium2 bundles PDFium, which reads untrusted PDFs, and no scanner reports PDFium's vulnerabilities, so the lock follows its releases. Release notes: 5.16.0 updates PDFium 8149 to 8216 and the pdfium-binaries pin 8138 to 8218; 5.16.1 updates pdfium-binaries to 8230 and fixes source builds and old-PDFium fallbacks. No change to the Python API the renderer uses is listed.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 uv.lock pins pypdfium2 5.16.1
- [x] #2 The dependency floor in pyproject.toml is 5.16.1, so installs from PyPI never get the older PDFium
- [x] #3 just check passes and just renderer-drift-check reports no drift
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
uv lock --upgrade-package pypdfium2: 5.15.2 -> 5.16.1; floor raised to >=5.16.1 (a raised floor, not a loosened gate). just renderer-drift-check: no drift. Locally green: tests/quality/test_rendering.py and every test touching pages or the renderer (1266 passed), tests/rendering (911 passed, 1 skipped as root), lock-check, lint, format-check, typecheck, imports, deps, secrets; cov-diff runs in CI (no code changed). DoD #1 stays unchecked: a dependency bump adds no behaviour, so no test could be red first; the existing renderer suites are the evidence. DoD #2 and #4 are met by the PR's required checks and its squash merge, after this commit.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Locked pypdfium2 5.16.1 (PDFium 8230 binaries, up from the 5.15.2 build) and raised the dependency floor to match, so the renderer that reads untrusted PDFs follows the newest release as decision-42 requires. Closes #279.
<!-- SECTION:FINAL_SUMMARY:END -->

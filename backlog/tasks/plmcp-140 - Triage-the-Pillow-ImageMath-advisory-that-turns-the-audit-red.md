---
id: PLMCP-140
title: Triage the Pillow ImageMath advisory that turns the audit red
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T22:02:48Z'
updated_date: '2026-12-22T22:03:41Z'
field_updated_at:
  status: '2026-12-22T22:03:41.864Z'
  content: '2026-12-22T22:03:41.864Z'
labels: []
dependencies: []
type: chore
ordinal: 128000
workflow_history:
  - at: '2026-12-22T22:02:50Z'
    status: In Progress
  - at: '2026-12-22T22:03:41Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940, published 2026-12-22) affects pillow 13.0.0, the newest release, with no fixed version yet. It turns the required audit check red on every pull request. The flaw is in ImageMath integer division and modulo; the server never imports ImageMath (it renders pages with Image, ImageDraw and ImageFont), so the advisory does not apply. .pip-audit-ignore exists for exactly this case.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The advisory is in .pip-audit-ignore with the reason, the advisory link and the date
- [x] #2 just audit passes
- [x] #3 A test fails once the server imports ImageMath while the advisory is ignored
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
Red: test_every_skipped_advisory_names_the_code_it_must_stay_away_from failed before the entry. Green: 3 tests, just audit 'No known vulnerabilities found, 1 ignored'. grep: src imports PIL Image, ImageDraw, ImageFont, ExifTags, TiffImagePlugin only (rendering/worker.py), never ImageMath. Deliberate: first entry in the audit allowlist, under its documented rule (does not apply); it is removed once Pillow releases a fix.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
GHSA-rr9w-vmjp-9cg9 (Pillow ImageMath) is skipped by the audit with its reason, link and date, because the server never uses ImageMath; a new test fails once it does or once an allowlist entry has no such guard. The audit passes again.
<!-- SECTION:FINAL_SUMMARY:END -->

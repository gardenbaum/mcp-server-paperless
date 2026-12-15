---
id: PLMCP-124
title: Cover the OCR templates, zone OCR and release notes endpoints of 3.6
status: Done
assignee:
  - '@claude'
created_date: '2026-12-15T10:56:50Z'
updated_date: '2026-12-15T21:09:23Z'
labels: []
dependencies:
  - PLMCP-123
priority: medium
type: enhancement
ordinal: 115000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
paperless-ngx 3.6.0 added OCR templates (/api/ocr_templates/ with CRUD, test-zone and document-page-image), zone OCR (POST /api/documents/run_zone_ocr/ and /api/documents/{id}/run-zone-ocr/) and in-app release notes (GET /api/release_notes/). No tool covers them yet; docs/api-coverage.toml lists them as open under this task. Decide with the owner which tools fit the default profile's tool budget, then implement them test-first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The owner decided which of the new endpoints get tools and which are excluded
- [x] #2 Every new endpoint is covered by a tool or is an owner-approved exclusion in docs/api-coverage.toml
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [x] #1 Tests written first (red, then green) at every test level the change touches
- [x] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [x] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Owner decision (asked 2026-12-15, recommended): new opt-in toolset `ocr` with list_ocr_templates, get_ocr_template, create_ocr_template, update_ocr_template (PATCH), delete_ocr_template (confirm), test_ocr_zone, run_zone_ocr; exclusions: PUT /api/ocr_templates/{id}/ (PATCH does it), GET /api/ocr_templates/document-page-image/ (get_document_pages renders pages), GET /api/release_notes/ (Paperless's own release notes from GitHub, nothing of the archive).
2. Decision record for the toolset and the exclusions.
3. Test-first through domain port, adapter (schema guard), FakePaperless + contract tests, services, tools, surface snapshots, E2E (runs before the release).
4. Raise INSTRUCTIONS_LIMIT and OVERVIEW_GUIDE_LIMIT to the measured worst case, approved with the decision.
5. api-coverage.toml/md, tools.md, configuration.md, README counts; just check.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-15: The owner chose on the decision card "Welche Tools soll PLMCP-124 bekommen, samt höherer Textlimits?" the option "Toolset ocr, 7 Tools" (opt-in toolset ocr with list/get/create/update/delete_ocr_template, test_ocr_zone, run_zone_ocr; guide limit about +200 bytes, instructions about +40; PUT /api/ocr_templates/{id}/, the page image and the release notes excluded).

2026-12-15: The owner chose on the decision card "Darf ich bei OCR die kleinen Feld-Ausschlüsse wie bei Saved Views übernehmen?" the option "Ja, wie empfohlen": query:ordering of the template list, owner/set_permissions of templates, all/filters/excluded_documents of run_zone_ocr and query:version of run-zone-ocr are excluded (decision-117).
Deliberate gate changes: tests/tools/test_toolset_budget.py INSTRUCTIONS_LIMIT 1474 -> 1505 and OVERVIEW_GUIDE_LIMIT 3229 -> 3427 (measured worst case with ocr, approved with the first card); DEFINITION limit unchanged. Surface snapshots updated for the seven new tools only. README coverage sentence no longer mentions open operations, since none are left. The schema guard lists the 200 answer of run-zone-ocr as wrong in the schema: a skipped run has no task_id.
The E2E tests in tests/e2e/test_ocr.py run on GitHub before the release (e2e-full.yml), not locally.

2026-12-15 independent review: no Critical or Important findings. Fixed: run_zone_ocr idempotent_hint false (like reprocess_documents); test_zone docstring names Validation for an unknown document. Deferred (minor, no test depends on them): sample_document cannot be reset to null by update_ocr_template; combine_formats keys custom_field_<id> are passed as given; the fake treats fuzzy matching like literal, checks only the year of a date format, and answers 403 for a hidden document in a single zone OCR run; duplicate zone names are compared case-sensitively as in the fake.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
New opt-in toolset ocr with seven tools (list/get/create/update/delete_ocr_template, test_ocr_zone, run_zone_ocr) covers the OCR templates and zone OCR endpoints of paperless-ngx 3.6; PUT of a template, the page image and the release notes, and some list and selection fields, are owner-approved exclusions (decision-117). No API operation is open any more. Verified: test-first commits, local lint/types/imports/secrets/deps green and 100 % diff coverage, independent review (no Critical or Important findings; two minors fixed, the rest deferred in the notes), Codex review without findings, all required CI checks green on PR 208 (squash 52b04db). Risk: the live contract and E2E tests of the toolset run only in e2e-full.yml before the next release.
<!-- SECTION:FINAL_SUMMARY:END -->

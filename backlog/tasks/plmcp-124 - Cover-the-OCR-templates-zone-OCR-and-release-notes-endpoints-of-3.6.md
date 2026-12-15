---
id: PLMCP-124
title: Cover the OCR templates, zone OCR and release notes endpoints of 3.6
status: To Do
assignee: []
created_date: '2026-12-15T10:56:50Z'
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
- [ ] #1 The owner decided which of the new endpoints get tools and which are excluded
- [ ] #2 Every new endpoint is covered by a tool or is an owner-approved exclusion in docs/api-coverage.toml
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

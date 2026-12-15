---
updated_date: '2026-12-15T19:23:24Z'
id: decision-117
title: >-
  OCR templates and zone OCR get an opt-in toolset; page images, release notes
  and Paperless's own selections stay out
date: '2026-12-15T19:03:03Z'
status: accepted
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
paperless-ngx 3.6 adds OCR templates (named sets of page zones that read text into a document field or custom field), an endpoint that tests one zone on a document page, two actions that run zone OCR on one document or a selection, a page image endpoint for the zone editor and an endpoint with Paperless's own release notes (PLMCP-124, open since decision-116).

The owner was asked on 2026-12-15 "Welche Tools soll PLMCP-124 bekommen, samt höherer Textlimits?" and chose "Toolset ocr, 7 Tools". Asked the same day "Darf ich bei OCR die kleinen Feld-Ausschlüsse wie bei Saved Views übernehmen?", the owner chose "Ja, wie empfohlen".
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
- A new opt-in toolset `ocr` ("OCR templates, zone OCR"): `list_ocr_templates`, `get_ocr_template`, `create_ocr_template`, `update_ocr_template`, `delete_ocr_template`, `test_ocr_zone` and `run_zone_ocr`. Templates are named by name or id (decision-5), custom fields of zones by name or id.
- `update_ocr_template` sends a PATCH with only what is named; zones, if given, replace all zones, as Paperless stores them. `delete_ocr_template` and `run_zone_ocr` are destructive and need confirm (decision-6): a template has no trash, and zone OCR overwrites document fields. `test_ocr_zone` is read-only although it is a POST.
- `run_zone_ocr` sends one document to its own action, so Paperless can say that no template applies (`skipped`), and several to the selection action; it answers the task id. `from_webui` is always false.
- Left out, approved by the owner on 2026-12-15 ("Toolset ocr, 7 Tools"): `PUT /api/ocr_templates/{id}/` (PATCH does it without resetting what is left out); `GET /api/ocr_templates/document-page-image/{doc_id}/{page}/` (a page image for the web editor's zone overlay; `get_document_pages` renders pages, and zones are measured on any image size given as the source size); `GET /api/release_notes/` (Paperless's own release notes fetched from GitHub, nothing about the archive).
- Left out as fields, approved by the owner on 2026-12-15 ("Ja, wie empfohlen"), as for saved views: `ordering` of the template list (the tool lists templates in the order Paperless gives); `owner` and `set_permissions` of templates (a new template belongs to whoever creates it, as Paperless sets it; sharing templates is not part of this toolset); `all`, `filters` and `excluded_documents` of the selection action (the tools name documents by id, as every bulk tool does); `version` of the single-document action (zone OCR runs on the current version).
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- The toolset adds 31 bytes to the worst case of the instructions (1474 to 1505) and 198 to the guide of the overview (3229 to 3427); both limits are raised to what is measured.
- An operator who wants the tools adds `ocr` to `PAPERLESS_MCP_TOOLSETS`; the default profile does not change.
- The fake does no OCR: a tested zone reads text a test gives it, and a run writes nothing. What OCR reads is held by the live tests only.
<!-- SECTION:CONSEQUENCES:END -->


## Enforcement

- `tests/tools/test_ocr.py`: the toolset offers its seven tools, none in the default profile, three in read-only mode; deleting a template and running zone OCR need confirm.
- `tests/contract/test_ocr.py` (fake and live 3.6.1): templates keep their zones in order, an update with zones replaces all of them, a tested zone changes nothing, zone OCR on one document is queued with a template and skipped without one, and what Paperless refuses is refused.
- `tests/e2e/test_ocr.py`: a zone over a seeded page reads its text, and a template is created, changed, run and deleted through the tools.
- `tests/tools/test_toolset_budget.py`: the raised limits of the instructions and the guide.
- `docs/api-coverage.toml` and `tests/quality/test_api_coverage.py`: the exclusions above, quoted with their date.

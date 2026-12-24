---
id: PLMCP-135
title: Read custom fields whose select options hold null
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T19:00:36Z'
updated_date: '2026-12-20T19:13:19Z'
labels:
  - bug
dependencies: []
priority: high
type: bug
ordinal: 124000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub issue #247: with paperless-ngx 3.6.2, list_taxonomy (custom fields) and search_documents fail with 'Paperless sent an unexpected response for GET /api/custom_fields/'. Paperless 3.6.2 answers boolean (and other non-select) custom fields with extra_data {"select_options": [null], "default_currency": null}. The adapter's _Option model in src/mcp_server_paperless/paperless/taxonomy.py requires id and label for every entry, so one null entry fails the whole list. Paperless validates select_options only for data_type select.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Reading custom fields succeeds when a non-select field's extra_data.select_options holds null entries, and such a field has no select options
- [x] #2 A select field whose select_options hold a null entry is read with its other options; the null entry is skipped
- [x] #3 Updating a select field without new options sends back only its real options, without the null entries
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [x] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Adapter tests (OpenAPI-validated fakes): a boolean field with select_options [null], a select field with a null entry, and an update of such a select field; run red.
2. Let _Extra accept null entries and drop them wherever options are read (_item, _completed); parse options only for data_type select.
3. Service/tool-level test: list_taxonomy custom_field over the adapter with such a response.
4. Run affected tests, lint, format, typecheck, import contracts.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red: the three adapter tests and the composition-root test failed with 'Paperless sent an unexpected response for GET /api/custom_fields/' (pydantic: select_options.0 Input should be an object). Green after _Extra accepts null entries and exposes them filtered as .options, used by _item and _completed. Only paperless/taxonomy.py parses select_options from Paperless; services work on the domain SelectOption tuples, so search_documents (which resolves custom fields through the same reader) is fixed by the same change.

Gates: just lint, format-check, typecheck (0 errors), imports (10 kept), lock-check, deps, secrets pass; just cov-diff origin/main: 15089 passed, 6 skipped, total coverage 99.96 %, diff coverage 100 % (5 lines). No snapshot, gate or decision changes. DoD #2 (CI green) and #4 (merged) stay unchecked until the PR runs and merges.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Fixes GitHub issue #247. paperless-ngx 3.6.2 answers non-select custom fields (e.g. boolean) with extra_data.select_options [null]; the taxonomy adapter required every entry to be an object, so GET /api/custom_fields/ failed as an unexpected response and list_taxonomy(custom_field) and search_documents broke. _Extra in paperless/taxonomy.py now accepts null entries and exposes the real options as .options; _item (reads) and _completed (the read-back on a select field update) use it, so null entries are skipped and never sent back. Options are still mapped only for data_type select. Tests: three adapter tests (boolean field with [null], select field with null entries, rename of such a select field) and a composition-root test calling list_taxonomy over the real adapter with a schema-guarded 3.6.2 answer; all were red first. No other code parses select options from Paperless.
<!-- SECTION:FINAL_SUMMARY:END -->

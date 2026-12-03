---
id: PLMCP-100.2
title: 'Pick among matches b: select options and update_documents'
status: Done
assignee:
  - '@claude'
created_date: '2026-11-25T17:37:40Z'
updated_date: '2026-12-03T16:37:50Z'
labels:
  - tools
dependencies:
  - PLMCP-100.1
parent_task_id: PLMCP-100
priority: low
type: enhancement
ordinal: 113000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Second part of PLMCP-100 (design-plmcp-100.md, approved with all recommendations on 2026-11-24): two options with one label cannot be told apart today, and update_documents collects the errors of its items, so the question gets lost there.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On a write an ambiguous label of a select option lets the user pick an option, for a document's value and for an option to rename or remove, also when labels are equal
- [x] #2 update_documents, and upload_documents for the metadata of the whole batch, ask when every refused item is ambiguous, and keep the present collected error otherwise
- [x] #3 Decline, cancel, malformed answers, reads and dry runs keep the present error; nothing is written twice
- [x] #4 Tests at service, tool (both protocol eras, stdio and HTTP) and E2E level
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
1. pick_option shared by a document's select value and the option to rename or remove.
2. update_documents: the collected error carries the first question when every refused item is ambiguous.
3. Tests at service, tool, stdio, E2E; red against the source of part 1.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red first: the new tests were written before they ran, with the code; then run against the source of part 1 in an archive copy: 40 failed (service and tool), green with the code. Workflow actions store option values as given and resolve no label (unchanged, outside this task). upload_documents already asked with part 1, because the metadata is resolved once for the whole batch.

Limit changed, owner 2026-11-26, verbatim: "Grenze auf 5402" (translation: "limit to 5402"), answering whether WORST in tests/tools/test_confirmation_text.py may go from 5388 (decision-73) to 5402: tags whose names look alike once cut now carry their id, which makes the worst refusal of update_documents 14 characters longer. Codex review of c754c431: the topic of an option question was the field name too, so a field renamed while the user chose was another topic; it is now the field id alone.

Finalized after merge (#190, 80fd1e6). Tests: services (test_custom_values, test_taxonomy_edits, test_bulk_updates), tools/test_choices.py, e2e/test_choices.py; WORST limit 5388 -> 5402 approved by the owner and stated in the PR; decision-113. Evidence (2026-12-03): CI green on the PR head; E2E full suite green on main 3b0b740 (run 45855183087), the commit released as 0.5.0.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Ambiguous labels of select options can be picked, also equal ones, and update_documents asks when every refused item is ambiguous (decision-113). Merged in #190.
<!-- SECTION:FINAL_SUMMARY:END -->

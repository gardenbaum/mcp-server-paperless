---
id: PLMCP-137
title: Move the reference and minimum release to paperless-ngx 3.6.2
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T12:45:17Z'
updated_date: '2026-12-21T13:47:45Z'
labels: []
dependencies: []
priority: high
type: bug
ordinal: 126000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The weekly e2e-latest run 50798494096 (2026-12-21, main 28d3eec) failed on paperless-ngx 3.6.2 in 6 of 10 shards. Two behaviour changes against 3.6.1: (1) POST /api/documents/{id}/notes/ now answers with the fresh note list that holds the new note (upstream #15094, notes no longer stale from prefetch), so add_note, which takes the new note as the one missing from the answer (decision-116), finds none and raises 'unexpected response'; (2) a rename to a name that another object of the owner already has is now rejected with 'Object violates owner / name unique constraint' even when the PATCH carries no owner (upstream #14960). 3.6.2 also requires the global view_note permission for document notes (#15077) and rejects malformed saved view display fields with 400 (#14954).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A new decision supersedes decision-116 and names 3.6.2 as reference and minimum
- [x] #2 justfile, E2E compose image (tag and digest), vendored docs, E2E helpers and docs name 3.6.2; MINIMUM_RELEASE is 3.6.2
- [x] #3 add_note finds the new note in the answer of the POST as 3.6.2 sends it (fake models 3.6.2)
- [x] #4 A rename to a taken name is rejected on the fake as on 3.6.2, in fake and live contract tests
- [x] #5 e2e-latest on 3.6.2 passes on the PR branch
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
1. Decision superseding decision-116 (3.6.2 reference and minimum).
2. Bump pins via test_reference_release first, then just docs-sync-paperless.
3. Fake: note POST answers the fresh list; add_note takes the new note from the answer (test first).
4. Fake views/objects: rename to a taken name rejected; contract test flipped.
5. Check view_note permission change against the contract test of selection rows.
6. Dispatch e2e-latest on the branch with version 3.6.2.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Read the 3.6.1..3.6.2 diff of paperless-ngx (serialisers.py, views.py). Fixed test-first:
- Notes: the POST answers the fresh list (#15094); add_note takes the newest matching note from the answer again, no second read. e2e bulk-limit test begins the limit after the first POST.
- Saved views: a rename to a taken name of the same owner is rejected (OwnedObjectSerializer.validate_unique_together, #14960); fake and contract test follow. Taxonomy kinds already were rejected by DRF's unique-together validator; mail rules have no rename contract test and were left as they are.
- view_note (#15077): a document shows no notes to a user without view_note; fake rows and notes_count follow, contract test flipped.
- Schema: version_index is required in version answers (fixture updated); saved view display_fields is a list or null, so the adapter's lenient validator for text/object values is gone with its three cases.
Deliberate decision change: decision-126 supersedes decision-116. docs-coverage regenerated (add_note no longer reads GET notes).

Evidence: e2e-latest run 50809368575 on the PR branch against 3.6.2 passed on all 10 shards (shard 9 re-run once after a Docker Hub auth error pulling redis, before any test ran). just check passed locally after the three version literals were fixed; required checks check (3.14), check (3.15), audit green on d706275. Codex review: no findings. Merged as PR 260.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
paperless-ngx 3.6.2 is the reference and minimum release (decision-126 supersedes decision-116). Fixed what 3.6.2 changed: add_note takes the new note from the POST answer again (fresh list, #15094), a saved view rename to a taken name is rejected (#14960), a document shows no notes without view_note (#15077), version_index is required and display_fields is a list or null (#14954). Verified by e2e-latest on 3.6.2 (10/10 shards) and green required checks. Not modelled: mail rule renames to a taken name (no contract test; behaviour unprobed).
<!-- SECTION:FINAL_SUMMARY:END -->

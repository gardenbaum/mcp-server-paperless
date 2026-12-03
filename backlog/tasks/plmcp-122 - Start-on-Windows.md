---
id: PLMCP-122
title: Start on Windows
status: Done
assignee:
  - '@claude'
created_date: '2026-11-25T18:53:55Z'
updated_date: '2026-12-03T16:37:49Z'
labels:
  - tools
dependencies: []
priority: medium
type: bug
ordinal: 112000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The server does not start on Windows: services/upload_listing.py reads os.O_CLOEXEC when it is imported, which Windows does not have (found by the hosted Windows job on PLMCP-118). What protects uploads by path and saving on POSIX (dir_fd, O_NOFOLLOW) has no equivalent there: these are refused with a reason (decision-45), and must stay so.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 python -m mcp_server_paperless --help and a stdio start with a tools/list work on Windows, proven by a hosted Windows job
- [x] #2 Every other Windows-only obstacle at import or start is found and fixed or listed
- [x] #3 Uploading by path and saving are no less safe than before: what has no equivalent on Windows is refused there with a reason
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
1. Red: tests/test_start.py in the hosted Windows job: every module imports, --help, a stdio start with tools/list, paths refused where they cannot be opened safely; tests/test_cli.py there too (HTTP start).
2. Green: what Windows lacks is asked for with getattr, as next to it; nothing of it is used where paths are refused. --help, which no platform had.
3. List what Windows lacks.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Finalized after merge (#191, 02baeb0). AC1: tests/test_start.py (every module imports, --help, stdio start with tools/list) and tests/test_cli.py run in the hosted rendering-windows job, step 'Test that the server starts on Windows' green on CI run 45680301488. AC2: the only obstacle at import was os.O_CLOEXEC in services/upload_listing.py, now read with getattr; the import of every module and the stdio start pass on Windows, so no other obstacle remains. AC3: test_without_safe_opening_every_use_of_a_path_is_refused runs where dir_fd/O_NOFOLLOW are missing; docs/configuration.md says saving and uploading by path are refused on Windows (decision-45). Red commit before the fix in the PR. Evidence (2026-12-03): CI green on the PR head; E2E full suite green on main 3b0b740 (run 45855183087), the commit released as 0.5.0.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The server starts on Windows: what Windows lacks is read with getattr, --help answers, and paths stay refused there with a reason. A hosted Windows job runs the start tests. Merged in #191.
<!-- SECTION:FINAL_SUMMARY:END -->

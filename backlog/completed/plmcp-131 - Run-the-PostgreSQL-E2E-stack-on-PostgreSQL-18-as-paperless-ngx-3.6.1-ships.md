---
id: PLMCP-131
title: Run the PostgreSQL E2E stack on PostgreSQL 18, as paperless-ngx 3.6.1 ships
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T21:35:33Z'
updated_date: '2026-12-16T23:08:35Z'
labels:
  - e2e
  - dependencies
dependencies: []
ordinal: 121000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The compose files of paperless-ngx 3.6.1 (the reference release, decision-116) ship postgres:18; tests/e2e/compose.postgres.yaml still runs 17-alpine. decision-120 binds the major of the E2E PostgreSQL image to the reference release and says it is raised by hand. Raise the overlay to 18-alpine pinned by digest and run the postgres_e2e tests on it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 tests/e2e/compose.postgres.yaml runs postgres:18-alpine pinned by digest
- [x] #2 The e2e-postgres job of e2e-full passes on PostgreSQL 18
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
1. Pin postgres:18-alpine by its index digest in the overlay (PG 18 moved PGDATA to /var/lib/postgresql/18/docker; the overlay mounts no volume, so nothing else changes).
2. No local live run (doc-2): the e2e-postgres job of e2e-full on main before v0.6.1 is the evidence.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Merged in #241; the e2e-postgres job of e2e-full on the v0.6.1 commit is the evidence for AC 2.

e2e-full run 49914465135 on b5029f8 (the v0.6.1 commit): e2e-postgres passed on postgres:18-alpine, all 14 jobs green. DoD 1 does not apply (no code).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The PostgreSQL overlay of the E2E stack runs postgres:18-alpine pinned by digest, as paperless-ngx 3.6.1 ships PostgreSQL 18 (decision-120). Merged in #241; e2e-postgres passed in e2e-full run 49914465135 on the v0.6.1 commit.
<!-- SECTION:FINAL_SUMMARY:END -->

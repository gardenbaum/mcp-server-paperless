---
updated_date: '2026-12-21T12:46:36Z'
superseded_by: decision-126
id: decision-116
title: paperless-ngx 3.6.1 is the reference and the minimum release
date: '2026-12-15T09:44:46Z'
status: superseded by decision-126
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
decision-43 made paperless-ngx 3.5.1 the reference and the minimum release. Paperless-ngx 3.6.0 and 3.6.1 change behaviour the server and its tests rely on, which made the weekly e2e-latest run fail (issue 206): POST and DELETE on `/api/documents/{id}/notes/` answer with the note list as it was before the change, unknown API paths and paths without their trailing slash answer a JSON 404 instead of a redirect (upstream d1251aaef), and a blank mail rule `action_parameter` is accepted (upstream 5ee2236be). 3.6 also adds OCR templates, zone OCR and in-app release notes. The owner decided on 2026-12-15 that 3.6.1 becomes the reference and the minimum, for the same reason as before: one behaviour in the fake and the tests.
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
- The reference release is paperless-ngx 3.6.1: `PAPERLESS_VERSION` in the justfile, the image digest in `tests/e2e/compose.yaml`, the vendored docs in `docs/vendor/paperless` and the E2E helpers name the same release.
- 3.6.1 is the minimum supported release (`MINIMUM_RELEASE`). 3.6.0, 3.5.x and older are not supported; the server warns about them as before (decision-57).
- The fake models 3.6.1 only; live tests do not branch on the release.
- The adapter does not trust the answer of a note POST to hold the new note: when it lacks it, the notes are read again.
- The pin and the minimum move only by a new decision that supersedes this one.
- Supersedes decision-43. Its statements on the E2E tiers and on manual workflow triggers stand unchanged, with 3.6.1 in place of 3.5.1. Mentions of 3.5.1 elsewhere report what was probed then and stay as history; where 3.6.1 behaves differently, 3.6.1 governs.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- Users of 3.5.x or 3.6.0 have to upgrade; the server warns about the older release in its log and in `get_instance_overview`.
- The OCR templates, zone OCR and release notes endpoints of 3.6 have no tools yet; that is follow-up work, not part of this move.
<!-- SECTION:CONSEQUENCES:END -->

## Alternatives

<!-- SECTION:ALTERNATIVES:BEGIN -->
- Reference 3.6.1 with 3.5.1 kept as the minimum: two behaviours in code and live tests; rejected by the owner.
<!-- SECTION:ALTERNATIVES:END -->



## Enforcement

- `tests/quality/test_reference_release.py`: the justfile, the E2E compose image (tag and digest), the E2E helpers, the vendored `UPSTREAM` and `MINIMUM_RELEASE` name one release, and the README, the configuration docs and the plugin README name it as the minimum.
- `tests/fakes/test_paperless.py`: the fake reports 3.6.1.
- `tests/adapter/test_notes_and_trash.py`: a note POST answered with the notes before it is followed by a read of the notes, and the new note is the one that was not there before.
- The contract tests marked `decision-116` (`tests/contract`): the new note is found, unknown and slash-less API paths are not found, and a blank mail rule parameter is accepted, on the fake and on the live 3.6.1 stack.
- `tests/quality/test_e2e_ci.py` and `tests/quality/test_scheduled_jobs.py` keep the nightly `e2e-full` run on the pinned stack and the weekly `e2e-latest` run on the latest release.

---
superseded_by: decision-127
updated_date: '2026-12-29T08:24:53Z'
id: decision-126
title: paperless-ngx 3.6.2 is the reference and the minimum release
date: '2026-12-21T12:46:16Z'
status: superseded
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
decision-116 made paperless-ngx 3.6.1 the reference and the minimum release. Paperless-ngx 3.6.2 changes behaviour the server and its tests rely on, which made the weekly e2e-latest run fail (run 50798494096, 2026-12-21): a note POST answers with the fresh note list, which holds the new note (upstream #15094), where 3.6.1 answered with the list as it was before the POST; and an update checks the owner / name unique constraint also when it does not carry the owner (upstream #14960), so a rename to a name the owner already uses is rejected where 3.6.1 accepted it. 3.6.2 also requires the global view_note permission for document notes (#15077) and rejects malformed saved view display fields with a 400 (#14954). The owner asked on 2026-12-21 to fix the run and to do the update properly; as with decision-116, one release in the fake and the tests is simpler than two behaviours.
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
- The reference release is paperless-ngx 3.6.2: `PAPERLESS_VERSION` in the justfile, the image digest in `tests/e2e/compose.yaml`, the vendored docs in `docs/vendor/paperless` and the E2E helpers name the same release.
- 3.6.2 is the minimum supported release (`MINIMUM_RELEASE`). 3.6.1 and older are not supported; the server warns about them as before (decision-57).
- The fake models 3.6.2 only; live tests do not branch on the release.
- The adapter takes the new note from the answer of the note POST: the newest note in it with the text and the format that were sent. It no longer reads the notes again.
- The pin and the minimum move only by a new decision that supersedes this one.
- Supersedes decision-116. Its statements stand with 3.6.2 in place of 3.6.1, except the one on reading the notes again. Mentions of 3.6.1 and 3.5.1 elsewhere report what was probed then and stay as history; where 3.6.2 behaves differently, 3.6.2 governs.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- Users of 3.6.1 and older have to upgrade; the server warns about the older release in its log and in `get_instance_overview`.
- add_note needs one request instead of two again.
<!-- SECTION:CONSEQUENCES:END -->


## Alternatives

<!-- SECTION:ALTERNATIVES:BEGIN -->
- Keep 3.6.1 as the minimum and make add_note work on both: two behaviours in the fake and the live tests, which decision-116 rejected.
<!-- SECTION:ALTERNATIVES:END -->

## Enforcement

- `tests/quality/test_reference_release.py`: the justfile, the E2E compose image (tag and digest), the E2E helpers, the vendored `UPSTREAM` and `MINIMUM_RELEASE` name one release, and the README, the configuration docs and the plugin README name it as the minimum.
- `tests/fakes/test_paperless.py`: the fake reports 3.6.2.
- `tests/adapter/test_notes_and_trash.py`: the new note is taken from the answer of the POST, without a second request.
- The contract tests marked `decision-126` (`tests/contract`): the new note is found, and a rename to a taken name is rejected, on the fake and on the live 3.6.2 stack.

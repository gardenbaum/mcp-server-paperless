---
id: decision-127
title: paperless-ngx 3.6.3 is the reference and the minimum release
date: '2026-12-29T08:24:50Z'
status: accepted
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
decision-126 made paperless-ngx 3.6.2 the reference and the minimum release. On 2026-12-28 the weekly drift workflow opened issue #278: the latest 3.x release is 3.6.3. Its API changes, read in the upstream diff v3.6.2..v3.6.3 (the generated OpenAPI schema is unchanged):

- A note shows its author (`user`) only to a reader with the global `view_user` permission or to the author; to everyone else the author is null (#15116), in the note list, the answer of a note POST and the notes of a document.
- An OCR template that a user other than a superuser creates for, or hands to, another owner is disabled, and a shared editor who does not own a template cannot change `enabled`: the update drops it (#15125).
- A search term the analyzer splits (ORD-2003, 2026-03-15) requires every part (#15105); 3.6.2 matched any part.

The owner asked on 2026-12-29 to fix the open issues properly; as with decision-126, one release in the fake and the tests is simpler than two behaviours.
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
- The reference release is paperless-ngx 3.6.3: `PAPERLESS_VERSION` in the justfile, the image digest in `tests/e2e/compose.yaml`, the vendored docs in `docs/vendor/paperless` and the E2E helpers name the same release.
- 3.6.3 is the minimum supported release (`MINIMUM_RELEASE`). 3.6.2 and older are not supported; the server warns about them as before (decision-57).
- The fake models 3.6.3 only: it hides the author of a note from a reader without `view_user` who did not write it. Its search already required every word of a term. It has no shared editors of OCR templates and the server sets no template owner, so the OCR template rule needs nothing in the fake.
- A note without an author is described as unknown or hidden, not as deleted.
- The pin and the minimum move only by a new decision that supersedes this one.
- Supersedes decision-126. Its statements stand with 3.6.3 in place of 3.6.2. Mentions of 3.6.2 and older elsewhere report what was probed then and stay as history; where 3.6.3 behaves differently, 3.6.3 governs.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- Users of 3.6.2 and older have to upgrade; the server warns about the older release in its log and in `get_instance_overview`.
- A token without `view_user` sees no author on the notes of other users.
- update_ocr_template on a template shared with the token user leaves `enabled` as it was; the answer reports the stored value.
<!-- SECTION:CONSEQUENCES:END -->

## Alternatives

<!-- SECTION:ALTERNATIVES:BEGIN -->
- Keep 3.6.2 as the minimum and accept both note behaviours: two behaviours in the fake and the live tests, which decision-116 and decision-126 rejected.
<!-- SECTION:ALTERNATIVES:END -->


## Enforcement

- `tests/quality/test_reference_release.py`: the justfile, the E2E compose image (tag and digest), the E2E helpers, the vendored `UPSTREAM` and `MINIMUM_RELEASE` name one release, and the README, the configuration docs and the plugin README name it as the minimum.
- `tests/fakes/test_paperless.py`: the fake reports 3.6.3.
- The contract test marked `decision-127` in `tests/contract/test_notes_and_trash.py`: a reader without `view_user` sees only their own name on notes, in the note list and in a document row, and a reader with it sees every author, on the fake and on the live 3.6.3 stack.
- The weekly `drift` workflow (`just drift-check`) opens an issue when a newer 3.x release appears.

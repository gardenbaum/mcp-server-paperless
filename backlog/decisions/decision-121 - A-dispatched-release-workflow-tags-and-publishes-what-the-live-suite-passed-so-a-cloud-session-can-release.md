---
id: decision-121
title: >-
  A dispatched release workflow tags and publishes what the live suite passed,
  so a cloud session can release
date: '2026-12-16T13:59:42Z'
status: accepted
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
Cloud sessions cannot push a tag (403 from the session's git proxy) and may not create one or a GitHub Release through the REST API (refused by auto mode and by the session type), so every release waited for the owner (v0.5.1 on 2026-12-09, v0.6.0 on 2026-12-16; the owner's own push of v0.6.0 was first refused by GitHub because the annotated tag carried a private e-mail address). Cloud sessions may dispatch workflows, as they do with e2e-full.yml. A tag pushed with the workflow token starts no workflow, so pypi.yml, image.yml, registry.yml and plugin-pin.yml would not run on a tag a workflow pushes. The owner asked for this on 2026-12-16 ("Ja, unbedingt das umsetzen.", on a release workflow started with version and commit that checks e2e-full, sets the tag, creates the release with the notes from the repository and starts PyPI, image and registry).
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
- `release.yml` runs only when dispatched, with the version tag and the full sha of a commit. In this order it refuses an invalid version or sha, a commit not on main, a tag that exists, missing or empty notes in `docs/releases/<version>.md` on the commit, and a commit without a passed run of `e2e-full.yml`; only then it creates the annotated tag as github-actions[bot], the GitHub Release from the notes (a pre-release for a version with a suffix), and starts `pypi.yml`, `image.yml`, `registry.yml` and `plugin-pin.yml` on the tag.
- Those four workflows take `workflow_dispatch` without inputs; their publishing jobs run for a push or a dispatch on a `v*` tag. Their own gates (commit on main, passed live suite on the tagged commit) stay unchanged.
- Release notes live in `docs/releases/` and reach main by pull request before the release.
- The owner can still tag by hand; then the pushed tag starts the four workflows as before.
- Supplements decision-33 and decision-112; supersedes nothing.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- A cloud session can cut a release from start to end, once `e2e-full.yml` passed on the commit. Whether auto mode lets it dispatch `release.yml` is seen at the first real release.
- Anyone with write access can dispatch the four publishing workflows on a `v*` tag; a tag already needs that access, and the gates are the same.
- A tag ruleset that limits who may create `v*` tags has to let GitHub Actions through.
<!-- SECTION:CONSEQUENCES:END -->


## Enforcement

- `tests/quality/test_release.py`: the trigger, inputs, permissions and every script of `release.yml` word for word and in order; it starts every workflow a pushed tag starts; each of them takes a dispatch and has no push-only tag gate; notes are kept in `docs/releases/`.
- `tests/quality/test_pypi.py`, `tests/quality/test_container.py`, `tests/quality/test_registry.py`, `tests/quality/test_plugin_pin.py`: the triggers and the tag gate that takes a push or a dispatch.

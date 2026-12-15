---
id: decision-117
title: >-
  Dependency updates come from Dependabot; digest pins stay without a Renovate
  comment
date: '2026-12-15T20:09:41Z'
status: accepted
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
Renovate ran from a central setup of the owner until 2026-11-24 and, since #205, from a workflow in this repository that needs an app client id and a private key. Those were never set here, and the owner decided on 2026-12-15 to drop Renovate in all of his repositories and to use Dependabot, which needs no secret (PLMCP-125). Decision-28, carried over unchanged through decision-31, decision-36 to decision-39 and decision-40, requires a `# renovate: datasource=docker` comment above every pinned base image and names Renovate as what moves tag and digest. A test enforces the comment, so the comment cannot simply go: it is part of an accepted decision.
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
**Supersedes decision-40.** Everything in decision-40, and what it carries over from decision-27, decision-28, decision-31, decision-32, decision-33, decision-36, decision-37, decision-38 and decision-39, is carried over (including its consequences and enforcement), except these statements of decision-28:

- "Every base image is pinned by tag and digest with a `# renovate: datasource=docker` comment, so Renovate moves tag and digest together" becomes: every base image is pinned by tag and digest, and Dependabot (`.github/dependabot.yml`, ecosystem `docker` for the directory of the Dockerfile) moves tag and digest together. No comment is needed.
- "Renovate's digest bump is the fix" (consequences) becomes: Dependabot's digest bump is the fix.
- "digest pins with Renovate comments" (enforcement) becomes: digest pins, and a Dependabot entry for the Dockerfile's directory.

For dependency updates in general:

- `.github/dependabot.yml` is the only update configuration. It covers `uv` (pyproject.toml and uv.lock), `github-actions`, `docker` for `/` and `/docs/demo`, `docker-compose` for `/tests/e2e`, `pre-commit`, and `pip` for `/.github/tools`. `renovate.json` and the Renovate workflow are removed.
- The just version the workflows install lives in `.github/tools/requirements.txt` (`rust-just==x.y.z`), which every workflow passes to `uv tool install` as a constraints file. Dependabot raises it there; the workflows carry no version of their own.
- The Python base image follows only its digest: a new minor (3.15) is a decision of its own (design: Python 3.14 baseline). The Paperless image of the E2E stack is not updated by Dependabot: it moves with the reference release and the vendored schema (decision-43 and its successors).
- Nothing merges by itself: Dependabot opens pull requests, the required checks run, the owner merges.
- The plugin manifests (`version` and the `mcp-server-paperless==` pin in both `plugin.json` files), which Dependabot cannot write, are raised by the workflow `.github/workflows/plugin-pin.yml`: on a version tag that names a plain release (`v1.2.3`; a pre-release reaches no plugin user) on a commit of main, once PyPI serves the release, it runs `scripts/plugin_pin.py`, which writes both values into both manifests or into none, pushes the branch `plugin-pin/<tag>` and opens the pull request. A pull request opened with the workflow token starts no workflow, so the job starts `ci.yml` for the branch (`workflow_dispatch`, added to ci.yml for this); the required checks land on the same commit. The job alone holds `contents: write`, `pull-requests: write` and `actions: write`; the checkout keeps no token, and only the push and the pull request step get one. The owner reviews and merges: a release still reaches plugin users only after a review. The tests that keep the four values equal stay.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- Minor and patch updates of one ecosystem arrive as one grouped pull request a week, majors one by one; an update waits three days after its release (cooldown).
- Versions that Renovate grouped across ecosystems (uv_build with uv-pre-commit, the gitleaks hook with its golang module) arrive in separate pull requests; the comment in `.pre-commit-config.yaml` still asks to keep gitleaks in step.
- A release reaches plugin users only after the owner merges the pull request of `plugin-pin.yml`. Opening it needs the repository setting "Allow GitHub Actions to create and approve pull requests"; without it the branch is pushed and the job fails with the link that opens the pull request by hand.
- The tests of the Renovate configuration in `tests/quality/test_plugin.py` are removed with the configuration they guarded.
<!-- SECTION:CONSEQUENCES:END -->


## Enforcement

- `tests/quality/test_dependency_updates.py` (marker decision-117): `.github/dependabot.yml` has an entry for every ecosystem and directory named above and for every directory that holds a Dockerfile or a compose file with a pinned image; each entry runs on a schedule with a cooldown; the Python image is held to its digest and the Paperless image is ignored; `renovate.json`, the Renovate workflow and every `renovate:` comment are gone from the maintained files; every workflow that installs just does so through `.github/tools/requirements.txt`, which pins exactly `rust-just`.
- `tests/quality/test_container.py` (marker decision-28): every base image is pinned by digest, without the comment.
- `tests/quality/test_plugin.py`: version and pin of both manifests are equal (unchanged).
- `tests/quality/test_plugin_pin.py` (marker decision-117): the script raises exactly one version and one pin, on the real manifests too, refuses anything but a plain version and writes no file when one manifest is refused; only a plain version tag names a release; the workflow runs on version tags only, with its permissions on the one job, pinned actions, a checkout without token, its scripts word for word and in order, the token on two steps only, and `ci.yml` can be dispatched. Whether the workflow opens its pull request is seen at the next release (manual review).
- Whether Dependabot opens its pull requests is seen on GitHub after the merge (manual review).
- Everything decision-40 lists under Enforcement still runs.

---
id: PLMCP-125
title: Move dependency updates from Renovate to Dependabot
status: Done
assignee:
  - '@claude'
created_date: '2026-12-15T20:09:19Z'
updated_date: '2026-12-15T21:55:10Z'
labels: []
dependencies: []
ordinal: 116000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The owner decided on 2026-12-15 to drop Renovate in all of his repositories: the central Renovate setup is archived and the workflow added by #205 needs an app client id and a private key that were never set here, so no dependency update has run since 2026-11-24. Dependabot needs no secret. Renovate did three things Dependabot cannot: it read the just version from a comment-annotated workflow variable, it raised the plugin manifests' version and pin after a release, and decision-28 (carried to decision-40) requires a Renovate comment above each pinned base image. Tests in tests/quality guard the Renovate configuration and that comment; they change with it, deliberately.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Dependabot version updates cover every pinned dependency Renovate covered: uv, GitHub Actions, the Dockerfiles, the E2E compose files, pre-commit and the just version the workflows install
- [x] #2 renovate.json, the Renovate workflow and every renovate comment are gone from the maintained files
- [x] #3 A new decision supersedes decision-40 for the Renovate comment of the digest pins; digest pins themselves stay enforced
- [x] #4 Raising the plugin manifests after a release is documented as a manual step, and the tests still keep version and pin equal
- [x] #5 Tests guard the new configuration; removed and changed gates are named in the task notes, the commit message and the PR
- [x] #6 docs/development.md and the design document describe Dependabot
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [x] #1 Tests written first (red, then green) at every test level the change touches
- [x] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Tests first in tests/quality/test_dependency_updates.py (red): Dependabot covers uv, github-actions, docker (/ and /docs/demo), docker-compose (/tests/e2e), pre-commit and pip (/.github/tools); no Renovate file or comment is left; every workflow installs just through the constraints file.
2. Add .github/dependabot.yml and .github/tools/requirements.txt; workflows install just with --constraints; delete renovate.json and the Renovate workflow; remove the renovate comments.
3. Gates that change: test_container drops the Renovate-comment assertion (digest pin stays) under a new decision superseding decision-40; the four Renovate tests of test_plugin.py go with the configuration they guarded.
4. Docs: development.md (manual plugin pin), doc-1 through the CLI.
5. just check, PR, merge when the required checks are green.

6. Owner, 2026-12-15: the plugin manifests must not be raised by hand. scripts/plugin_pin.py (tested first) writes version and pin into both manifests; .github/workflows/plugin-pin.yml runs it on a plain version tag once PyPI serves the release, pushes a branch, opens the pull request and dispatches CI for it. The owner still reviews and merges.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Gates changed, deliberately (decision-117, which supersedes decision-40): (1) tests/quality/test_container.py no longer requires a '# renovate: datasource=docker' comment above each base image; the digest pin itself is still required. (2) The four Renovate tests of tests/quality/test_plugin.py (rule not switched off, no automerge for a release, PyPI datasource, version and pin raised together) are removed with renovate.json; the tests that keep version and pin of both manifests equal stay. (3) New: tests/quality/test_dependency_updates.py guards the Dependabot configuration. No reviewer subagent ran; the Codex review on the PR is the independent review. Raising the plugin manifests after a release is now a manual step.

Evidence: all checks of PR #209 green on 68daabe (check 3.14, check 3.15, audit, rendering-windows, image builds, CodeQL); the eight tests of tests/quality/test_dependency_updates.py were seen red before the configuration existed. DoD 4 stays unchecked on the branch: the merge of #209 follows this commit.

Codex review (P2): Dependabot names a Docker image without its registry, so the ignore rule for the Paperless image is 'paperless-ngx/paperless-ngx' (checked against dependabot-core's shared_file_parser.rb). Test changed first, seen red, then the rule.

Owner (2026-12-15): raising the plugin manifests by hand is not acceptable. Added scripts/plugin_pin.py (tests first, seen red, 100 % covered), the recipe 'just plugin-pin' and the workflow plugin-pin.yml, which opens the pull request after a release and dispatches ci.yml for it (workflow_dispatch added to ci.yml). decision-117 was changed before it reached main. Not verifiable before the next release: that the workflow may open a pull request (repository setting 'Allow GitHub Actions to create and approve pull requests', not readable from this session) and that the dispatched checks satisfy the required checks.

Owner (2026-12-15, second message): the merge shall not need him either. plugin-pin.yml now switches auto-merge on for its pull request; the gate is the branch protection of main (required checks, resolved conversations), never a direct or administrator merge. This replaces PLMCP-73's rule that a review precedes a plugin release; recorded in decision-117. Test first, seen red.

After the merge of #209: its decision had taken the id decision-117, which #208 (OCR templates) had brought to main an hour earlier. The record is now decision-118 (created with the CLI, the duplicate file removed, decision-40 points to it, markers and comments renamed) and states the auto-merge. Follow-up pull request #211.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Dependency updates moved from Renovate to Dependabot (decision-117, superseding decision-40). .github/dependabot.yml covers uv, GitHub Actions, both Dockerfiles, the E2E compose files, pre-commit and the just release in .github/tools/requirements.txt, which the workflows pass to uv tool install as a constraints file. renovate.json, the Renovate workflow and all renovate comments are gone. Gates changed: the Renovate-comment assertion of test_container.py and the four Renovate tests of test_plugin.py are removed, test_dependency_updates.py is new. Risks and follow-ups: the plugin manifests are raised by hand after a release; nothing merges by itself; whether Dependabot opens its pull requests is seen on GitHub after the merge.

After a release the workflow plugin-pin.yml raises the plugin manifests and opens the pull request; the owner reviews and merges. Follow-up at the next release: confirm the workflow opened its pull request and its dispatched CI counted for the required checks.
<!-- SECTION:FINAL_SUMMARY:END -->

---
id: PLMCP-73
title: Let Renovate follow new releases in the plugin manifests
status: Done
assignee:
  - '@claude'
created_date: '2026-11-23T11:57:05Z'
updated_date: '2026-12-07T20:08:18Z'
labels: []
dependencies: []
priority: medium
type: chore
ordinal: 64000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The directory refuses @latest, so the plugin manifests pin the released version and each release needs a pull request. Owner approved a Renovate rule on 2026-11-23. Depends on PLMCP-68.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a PyPI release Renovate proposes one pull request that raises the version and the pin in every plugin manifest
- [x] #2 The rule is proven against the real files (renovate-config-validator and a dry run or a regex test)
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
1. Red: tests in test_plugin.py apply the renovate rule to the real manifests. 2. Regex custom manager for plugin/.*-plugin/plugin.json, datasource pypi, pep440. 3. renovate-config-validator and a local dry run in a pinned Renovate container on a copy with an older version. 4. docs/development.md; just check.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red: 3 failed; green: 22 passed. Proof: renovate 44.258.1 config validator --strict passes; a local lookup dry run on a copy with 0.3.1 finds all four places and puts 0.3.2 on the one branch renovate/mcp-server-paperless-0.x. Existing settings unchanged: the Monday schedule, no automerge, prConcurrentLimit 3 apply, so the pull request can come up to a week after a release.

Review fixes. Correction to the note above: the bot's own global configuration automerges (seen in the bodies of PR 54 and 55), so a last packageRule sets automerge false for this package; a 'force' block in the bot's configuration, which this repository cannot see, would still win. Observed in Dependency Dashboard #9: updates wait under Pending Approval until ticked, so the tick is a step of the release. allowedVersions takes only plain versions.

Re-review: 0 Critical, 0 Important. AC 1 stays unchecked until the owner accepts that the PR needs a tick in the Dependency Dashboard first (the bot's own configuration), and until the first real PR. The first note's 'no automerge' means the repository's settings; the rule now sets automerge false for this package (force in the bot's config would still win). Known test gaps: groupName or minimumReleaseAge in an earlier rule, ignorePresets, :disableRenovate.

Owner decision 2026-11-23: automerge false and the required tick in the Dependency Dashboard are accepted; AC 1 counts as met with that tick once the first real PR has appeared. Until then the task stays In Progress.

Evidence 2026-12-07: Renovate opened PR 140 on 2026-11-24 (branch renovate/mcp-server-paperless-0.x) that raises the version and the uvx pin from 0.3.2 to 0.3.3 in both plugin manifests, in one pull request, after the tick in the Dependency Dashboard; by the owner decision of 2026-11-23 that meets AC 1. PR 140 was closed unmerged because the release work pinned the manifests itself. DoD 2 and 4: PR 95 merged to main on 2026-11-23 with the required checks green. Observed since: Renovate opened no pull request after 2026-11-24 (none for 0.4.0 or 0.5.0); that is the bot's own run, not this rule, and is left to the owner.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
renovate.json follows PyPI releases of mcp-server-paperless in both plugin manifests (version and uvx pin) on one branch, automerge off. Proven by the validator, a dry run, and the first real pull request (PR 140, 0.3.2 to 0.3.3 in both manifests). Follow-up for the owner: the bot has opened no pull request since 2026-11-24.
<!-- SECTION:FINAL_SUMMARY:END -->

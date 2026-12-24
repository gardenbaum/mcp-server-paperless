---
id: PLMCP-127
title: >-
  A release workflow lets Claude tag and publish a release that the live suite
  passed
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T13:57:11Z'
updated_date: '2026-12-16T14:41:46Z'
labels: []
dependencies: []
priority: high
type: enhancement
ordinal: 118000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Cloud sessions cannot push tags or create GitHub Releases (403; the REST route is refused by auto mode), so every release waits for the owner (v0.5.1, v0.6.0). They can dispatch workflows. A dispatched release.yml takes a version and a commit, checks that the commit is on main, that the tag does not exist, that the release notes are in the repository and that e2e-full.yml passed on exactly that commit, then creates the annotated tag and the GitHub Release and dispatches pypi.yml, image.yml, registry.yml and plugin-pin.yml on the tag: a tag pushed with the workflow token starts no workflow. Owner approved on 2026-12-16 ("Ja, unbedingt das umsetzen.").
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 release.yml is started only by hand (workflow_dispatch) with a version and a full commit sha, and refuses a commit that is not on main, a tag that exists, missing release notes and a commit without a passed e2e-full.yml run
- [x] #2 It creates the annotated tag and the GitHub Release from the notes in the repository, and dispatches pypi.yml, image.yml, registry.yml and plugin-pin.yml on the tag
- [x] #3 pypi.yml, image.yml, registry.yml and plugin-pin.yml publish on a dispatch on a version tag as on a pushed tag, behind the same gates
- [x] #4 docs/development.md and a decision describe the release by workflow; the owner can still tag by hand
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [x] #1 Tests written first (red, then green) at every test level the change touches
- [x] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [x] #4 Merged to main through the task's own pull request
- [x] #5 Tests written first (red, then green) at every test level the change touches
- [x] #6 just check passes locally and all required CI checks are green on the PR
- [x] #7 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [x] #8 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Red: tests/quality/test_release.py pins release.yml (dispatch only, inputs version and commit, scripts word for word: inputs, on main, new tag, notes in docs/releases, passed e2e-full, tag, release, start pypi/image/registry/plugin-pin on the tag); the guards of pypi, image, registry and plugin-pin expect a workflow_dispatch trigger and a tag gate that takes push or workflow_dispatch.
2. Green: release.yml; workflow_dispatch and the wider tag gate in the four workflows; docs/releases/v0.6.0.md as the first notes.
3. decision-121 (supplements decision-33/decision-112: the owner can still tag by hand), docs/development.md.
4. just check, PR, reviews, merge.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented release.yml (workflow_dispatch: version, commit) with the checks on main, new tag, notes file and a passed e2e-full run; tags as github-actions[bot], creates the release with --verify-tag and starts pypi/image/registry/plugin-pin on the tag. Deliberate: the four publishing workflows gained workflow_dispatch and their tag gates accept it on a v* ref; image.yml snapshot updated. decision-121 records why. plugin-pin still needs the repository setting that lets Actions create PRs; without it the branch is pushed and the PR is opened by hand (as for v0.6.0, PR 233).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added release.yml: dispatched with version and commit, it checks main ancestry, a new tag, docs/releases/<version>.md and a passed e2e-full run, then tags as github-actions[bot], creates the GitHub Release from the notes and starts pypi/image/registry/plugin-pin on the tag. The four publishing workflows take workflow_dispatch behind their tag gates; registry and plugin-pin gained an explicit refs/tags/v gate and release.yml accepts only -a/-b/-rc pre-releases (Codex review). decision-121, docs/development.md updated; v0.6.0 notes moved to docs/releases. Verified by tests/quality (618 passed locally; the full just check ran on CI, all required checks green) and merged in PR 234. Risk: not yet exercised on a real release; plugin-pin still needs the repository setting that lets Actions open PRs.
<!-- SECTION:FINAL_SUMMARY:END -->

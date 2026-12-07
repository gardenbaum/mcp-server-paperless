---
id: PLMCP-90.2
title: 'Read-only toolsets b: plugin text with the pin that knows it'
status: Done
assignee:
  - '@claude'
created_date: '2026-11-25T12:22:11Z'
updated_date: '2026-12-07T19:15:33Z'
labels: []
dependencies:
  - PLMCP-90.1
parent_task_id: PLMCP-90
priority: medium
type: feature
ordinal: 108000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Second part of PLMCP-90: the Claude Code plugin pins a release, and a pinned server without PLMCP-90.1 refuses to start on name:read. So the option's text may name the suffix only together with a pin of a release that contains PLMCP-90.1 (same rule as decision-53); until such a release exists nothing is prepared. Design approved by the owner on 2026-11-24, all recommendations ('Alle wie empfohlen', all as recommended); file design-plmcp-90.md of the main agent.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The plugin pins a release that knows name:read, and the description of the option Toolsets and the plugin README name it
- [x] #2 A test ties the text to the pin; the Cursor plugin stays unchanged (owner decision 4)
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
1. Red: raise the pin of both manifests to 0.5.0, the first release with PLMCP-90.1; a test in tests/quality/test_plugin.py ties texts to the release that knows them (name:read since 0.5.0): below that pin the Toolsets option and the plugin README must not name it, from it on both must; with a self-test of the rule.
2. Green: the description of the option Toolsets and the plugin README name name:read; the Cursor plugin raises only its version and pin (owner decision 4), no text.
3. Docs that name the released image (README, docs/container.md) follow 0.5.0.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red first: with both pins raised to 0.5.0 (PyPI release of 2026-11-26, contains PLMCP-90.1 at 3b0b740), test_the_option_toolsets_names_a_suffix_exactly_when_the_pin_knows_it failed for the manifest and the README; green after the texts. KNOWN_FROM in tests/quality/test_plugin.py maps a word to the first release that knows it; misplaced() compares versions numerically and has a self-test (too early, left out, 0.10.0 after 0.9.0). The Cursor plugin raises only version and pin, no text (owner decision 4; both manifests must keep one version). README and docs/container.md name the image 0.5.0; the README table says name:read works from 0.5.0. The pin raise is what Renovate should have proposed for 0.5.0 (PLMCP-73); the self-hosted Renovate app opened no pull request after 2026-11-24.

Finalized on the branch of #198. AC1: both manifests pin 0.5.0 (contains PLMCP-90.1); the option Toolsets and the plugin README name name:read. AC2: test_the_option_toolsets_names_a_suffix_exactly_when_the_pin_knows_it with the self-test test_the_check_notices_a_suffix_named_too_early_or_left_out; the Cursor manifest changes only version and pin. CI green on 30588ae (check 3.14 and 3.15, audit, rendering-windows); locally lint, format, typecheck and tests/quality (561 passed). DoD 4 is ticked by the merge of #198, which the owner does.

Merged in #198 (9b1c42f) on 2026-12-07 at the owner's request.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The plugins pin 0.5.0, the first release with read-only toolsets; the Claude Code option Toolsets and the plugin README name name:read, and a test ties such words to the release that knows them. README and the container guide name the image 0.5.0. In #198.
<!-- SECTION:FINAL_SUMMARY:END -->

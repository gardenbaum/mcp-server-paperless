---
id: PLMCP-138
title: Move the repository to Backlog.md 2.x and keep the drift check meaningful
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T18:41:34Z'
updated_date: '2026-12-21T19:59:07Z'
field_updated_at:
  status: '2026-12-21T19:59:07.630Z'
  content: '2026-12-21T19:59:07.630Z'
labels:
  - tooling
dependencies: []
ordinal: 127000
workflow_history:
  - at: '2026-12-21T18:41:35Z'
    status: In Progress
  - at: '2026-12-21T19:59:07Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3, 4, 5], dod: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub #262: the weekly drift check reports that CLAUDE.md and AGENTS.md carry the 1.57.4 instructions while 2.0.4 is out, and the owner wants the latest release (2026-12-21). Backlog.md 2.0 migrates a 1.x repository on its first command (archive/tasks to completed/, backlog_data_version in config.yml) and replaced the interactive 'backlog agents --update-instructions' menu that scripts/backlog_instructions.py drives: the managed block is now refreshed by 'backlog init'. Its instructions header carries the instructions version (2.0.0), not the CLI version (2.0.4), so comparing it with the npm release would report drift forever.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The repository data and the managed block of CLAUDE.md and AGENTS.md are migrated by the Backlog.md 2.x CLI itself
- [x] #2 just backlog-update refreshes the managed block with the 2.x CLI non-interactively; only that block may change
- [x] #3 The drift check compares the headers and the data version with what the latest CLI ships, so a current repository reports no drift
- [x] #4 Tests and scripts that read Backlog files know backlog/completed
- [x] #5 doc-2 describes the 2.x routine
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
1. Let the 2.0.4 CLI migrate the repository and commit that alone.
2. Rewrite scripts/backlog_instructions.py: refresh via backlog init on a scratch copy, check against what the latest CLI ships (instructions and data version).
3. Workflow installs the latest CLI before the check; tests and docs follow backlog/completed.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Backlog.md 2.0.4 writes instructions header 2.0.0 and data v2.0.2, read from a throwaway 'backlog init scratch --defaults --no-git'. The interactive 'backlog agents --update-instructions' menu is gone; 'backlog init <project_name> --defaults --no-agent-instructions --no-git' refreshes outdated blocks, so it runs on a scratch copy of the files and config.yml (init also adds config keys) and files are written back only after the outside-block and header checks pass. A plain command upgrades the data. The check refuses an installed CLI other than the npm latest. Verified with the real CLI: refresh of the 1.57.4 CLAUDE.md/AGENTS.md gives byte-identical files to the CLI's own migration; just backlog-drift-check on the branch reports no drift. Guard test test_renderer_drift now skips the backlog-only install step when comparing the two drift workflows (deliberate). CLAUDE.md decision-body exception narrowed: the 2.x CLI sets Context/Decision/Consequences/Alternatives, only Enforcement is written by hand. Cloud environment setup script now installs backlog.md@latest. just check: 15106 passed after one fix (renderer guard), diff coverage 100 %.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The repository runs on Backlog.md 2.x (2.0.4): data migrated by the CLI, just backlog-update refreshes the managed block through backlog init on a scratch copy, and the weekly drift check compares the instructions and data versions the latest release ships, so it no longer reports a 2.0.0 header as behind 2.0.4. Closes GitHub #262.
<!-- SECTION:FINAL_SUMMARY:END -->

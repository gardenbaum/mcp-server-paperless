---
id: PLMCP-139
title: Let AI assistants and directories find and cite the project
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T21:49:22Z'
updated_date: '2026-12-22T22:01:22Z'
field_updated_at:
  content: '2026-12-22T22:01:22.805Z'
  status: '2026-12-22T22:01:22.805Z'
labels: []
dependencies: []
type: docs
ordinal: 128000
workflow_history:
  - at: '2026-12-22T21:49:24Z'
    status: In Progress
  - at: '2026-12-22T21:57:00Z'
    checked: {ac: [1, 2, 3, 4, 5]}
  - at: '2026-12-22T22:01:22Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The owner wants the project easier to find in web search, GitHub search and AI assistants (2026-12-22). Two web searches did not find it, GitHub search ranks it 9th for its own name. The awesome-mcp-servers maintainer prioritises entries whose README links to their Glama listing (PR punkpeye/awesome-mcp-servers#20457, open since 2026-11-23), and the README has no such link. AI search answers cite FAQ-shaped text and llms.txt files; the repository has neither. The demo caption names paperless-ngx 3.4.2, but PLMCP-132 recorded it against 3.6.1. Outward steps (PR comment, Docker MCP Catalog submission, community posts) are drafted for the owner, not posted.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The README links to the Glama listing of the server with its badge
- [x] #2 The README has an FAQ section answering the questions users ask an assistant, each answer true to the code
- [x] #3 An llms.txt at the repository root follows the llmstxt.org format and links only to pages that exist
- [x] #4 The demo caption names the paperless-ngx release it was recorded against
- [x] #5 Tests guard the Glama link, the FAQ and llms.txt
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [ ] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [ ] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Red: docs tests for the Glama badge, an FAQ section with question headings, its navigation link, llms.txt format and links, and the comparison row's tool counts; llms.txt joins the pages whose links, sizes and names are checked.
2. Green: Glama badge and FAQ in the README, llms.txt at the root, demo caption and comparison row corrected.
3. Outward steps drafted for the owner (PR comment, Docker MCP Catalog entry, community posts), nothing posted.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red: 9 docs tests failed before the change (no llms.txt, no Glama badge, no FAQ, comparison row 20 / 91 although the catalogue has 118 tools). Green: 107 docs tests, 673 quality tests.
Deliberate: the comparison row of this server said 91 tools in total, stale since later toolsets; a new test now ties it to the catalogue. The demo caption said paperless-ngx 3.4.2; PLMCP-132 recorded the GIF against 3.6.1 (its notes), the server version 0.3.2 is unchanged. No test can read the Paperless release out of the GIF, so the caption stays checked by eye.
Not changed: the README's container example still pins image 0.5.1 like docs/container.md; a published tag, deliberate example.
Outward drafts (owner posts): awesome-mcp-servers PR 20457 comment and updated entry line, Docker MCP Catalog server.yaml, community posts.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The README links its Glama listing with the score badge (asked for by the awesome-mcp-servers list) and has an FAQ with one heading per question, linked from its navigation. llms.txt at the root gives AI assistants the overview and links to every page for users, and is checked like the other pages. The comparison row now states 118 tools in total, guarded by a test, and the demo caption names paperless-ngx 3.6.1. The outward steps (PR comment, Docker MCP Catalog entry, community posts) are drafted for the owner.
<!-- SECTION:FINAL_SUMMARY:END -->

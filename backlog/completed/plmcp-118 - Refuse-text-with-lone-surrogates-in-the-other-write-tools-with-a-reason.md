---
id: PLMCP-118
title: Refuse text with lone surrogates in the other write tools with a reason
status: Done
assignee:
  - '@claude'
created_date: '2026-11-24T21:58:48Z'
updated_date: '2026-12-03T16:37:49Z'
labels:
  - tools
dependencies: []
priority: low
type: bug
ordinal: 99000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A lone surrogate cannot be sent, and a tool that passes one on ends with an internal error where the schema does not refuse it. PLMCP-108 refuses it in upload file names, the title of upload_document and version labels. Open: the title of update_document and update_documents, titles of PDF splits, names of taxonomy objects and the like, custom field values, and other free text of the write tools.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every write tool that takes free text refuses lone surrogates with a reason, also over stdio; a sweep over the tool surface shows it
- [x] #2 Nothing is sent before the refusal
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
1. Red: a sweep over the schemas of every tool of the full surface (HTTP and stdio variants) that puts a lone surrogate at every free text place, nested ones, list items, keys and free-form values too, and wants the reason and no call of a port; the same on the wire of a real stdio server, where the SDK drops such a message unanswered (probed); a self-test with a tool that does not refuse.
2. Green: one middleware that refuses before arguments are validated; over stdio the escapes are taken out of the line before the SDK's parser and the call is marked with the argument they were in.
3. The messages of uploads and version labels become the common one.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
One middleware (tools/text_refusal.py) refuses a lone surrogate anywhere in the arguments of a call of any tool, read tools too, before they are validated: nothing is asked of Paperless, the place is named, the text is not repeated. The sweep takes every free text place from the schemas the server offers (nested, list items, names of free values, free-form values), HTTP and stdio variants; a self-test shows that it finds a tool that does not refuse, and an independent look at the schemas that the tools left out hold no text.

Found: a real stdio client that sends a lone surrogate as a JSON escape (JSON.stringify does) got no answer at all, pydantic's JSON parser refuses the line and the SDK drops it. run_stdio now hands the SDK lines without such escapes; a call with one in its arguments becomes one that says only where it was, elsewhere U+FFFD stands there. The sweep runs on that wire, too. Over HTTP the 2026-07-28 protocol reaches the middleware, the older ones answer 400 with the parser's reason.

Deliberate: the messages of PLMCP-108 for a file name and a version label over the tools are now the common one (3 tool tests reworded; the service messages and tests stay); paths with lone surrogates are refused, too (no wire could carry them). Checked by hand: exit codes on SIGINT, SIGTERM and end of input are the same as before; a line of 100 MB takes 3 s through the pipe. 25 hand mutants, 24 killed (4 after better tests), one is the shortcut that returns an unchanged line. Not in an E2E test (no client library sends such a line).

decision-110 (proposed) records the filter of standard input. Its tests moved to tests/test_stdin.py (line ends, partial reads, end of input, long lines, child processes) and run in the hosted Windows job with the stdio sweep; no behaviour changed.

Independent review: a line the SDK rejects is never run (before, a cleaned line could be: an invalid byte, escapes without hex digits, a surrogate outside the arguments). A property test compares with the SDK's own parser, and the wire test sends such lines. Tests that pinned the wrong behaviour were corrected. Other requests are refused by a method nobody has. Ctrl-C three times deadlocked; the stream is not closed any more (compared with the server without the filter, 1 to 3 times). Lines without a surrogate escape skip the callbacks, none is kept. Found: the server does not start on Windows on main (os.O_CLOEXEC in services/upload_listing.py), so only the line logic is tested there. PLMCP-121 is the follow-up of PLMCP-117.

Finalized after merge (#189, 60f9195). AC1: tests/tools/test_text_refusal.py sweeps every free text place of every tool from the offered schemas, HTTP and stdio variants and on the wire of a real stdio process, with a self-test; tests/test_stdin.py covers the filter. AC2: the sweep asserts no port call. decision-110 is accepted. Evidence (2026-12-03): CI green on the PR head; E2E full suite green on main 3b0b740 (run 45855183087), the commit released as 0.5.0.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
One middleware refuses a lone surrogate anywhere in the arguments of any tool before validation, naming the place and sending nothing to Paperless; over stdio a filter turns such lines into refusable requests instead of dropped ones (decision-110). Merged in #189.
<!-- SECTION:FINAL_SUMMARY:END -->

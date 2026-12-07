---
id: PLMCP-121
title: Read or refuse every member of a multi-member compressed body
status: Done
assignee:
  - '@claude'
created_date: '2026-11-25T18:34:12Z'
updated_date: '2026-12-07T20:51:08Z'
labels:
  - safety
dependencies: []
priority: low
type: bug
ordinal: 112000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A gzip body with several members is legal, but a streamed download reads the first member only, silently (httpx2 did so before PLMCP-117, too; a page of the trash list refuses it). Reading all costs: about 15 lines in paperless/unpacking.py (a new decompressor when the data after the end starts like a member; zero padding and junk have to be told apart), a new zlib state per member (CPU for a body of many tiny members; memory stays bounded), and one answer that changes: a file that was short is then whole. Refusing is smaller but breaks a body that was read so far. Found by the review of PLMCP-117.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 read or refuse every member of a multi-member compressed body
<!-- AC:END -->

## Definition of Done
<!-- DOD:BEGIN -->
- [x] #1 Tests written first (red, then green) at every test level the change touches
- [ ] #2 just check passes locally and all required CI checks are green on the PR
- [x] #3 Snapshot, gate or decision changes are deliberate and explained in the PR description
- [ ] #4 Merged to main through the task's own pull request
<!-- DOD:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Tests first: a gzip body of several members is read whole by downloads, streamed reads, POST reads and trash pages, also when cut into one-byte pieces; zero padding, junk and a partial member header after a member are still refused (trash page) or left out (streamed reads).
2. paperless/unpacking.py: when a gzip member ends and what follows starts with the gzip magic 1f 8b, unpack it with a new decompressor; anything else after the end stays as before. Pieces of many tiny members are joined up to PIECE so memory stays bounded.
3. The memory test of a body of 256000 tiny members now reads them all: update its expected answer deliberately and say so.
4. just check, PR, CI, merge.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red: 3 trash-page tests and 30 streamed-read cases failed (several gzip members read as the first one only, or refused). Green after unpacking.py starts a new decompressor where a member ends and 1f 8b follows; padding, junk, a lone first byte or a cut header after a member stay refused on a trash page and left out on streamed reads. Deliberate test change: the memory test of 256000 tiny members (test_compressed_streams.py) now expects every member to be read (download over its limit is truncated, POST gives its first 1000 bytes, a stream gives all), not the first member only; memory stays under the 8 MB bound because the pieces of many members are joined up to PIECE. just check: 14792 passed, coverage 99.96%.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Every member of a multi-member gzip body is now read: paperless/unpacking.py starts a new decompressor where a member ends and the gzip magic follows. Zero padding, junk and a cut or broken member after the end are refused on a trash page and left out on streamed reads, as before; deflate is unchanged. Tests first at adapter level (trash pages, downloads, streamed GET and POST reads in pieces of 1 byte to whole). One deliberate test change: the memory test of 256000 tiny members now expects all of them within each read's limit; the 8 MB memory bound holds. DoD 2 and 4 are ticked once PR 201 is green and merged.
<!-- SECTION:FINAL_SUMMARY:END -->

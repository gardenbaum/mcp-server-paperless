---
updated_date: '2026-12-09T21:23:10Z'
id: decision-46
title: The attach limits of downloads stay
date: '2026-11-23T22:17:58Z'
status: accepted
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
The attach limit is 512 KiB by default and at most 32 MiB (`PAPERLESS_MCP_MAX_DOWNLOAD_BYTES`). PLMCP-76 asks to keep or change it from measured client limits.

Measured with the MCP SDK client over streamable HTTP, a blob resource with 1.5 KB of text: in handshake (legacy) mode 760 KiB pass and 767 KiB fail ("Server-sent event exceeded the 1048576 byte limit"); in auto mode 8 MiB pass. From documentation, not measured: Claude Code has 25,000 output tokens by default (a warning at 10,000), saves a result without images over 50,000 characters to a file, and fails an HTTP body or event over 16 MiB. Read in its source: VS Code turns resources that are no images into linked resources, with no size limit seen. No official figure was found for Cursor, Codex, Claude Desktop and claude.ai.

Measured in real clients on 2026-12-09 (server 0.5.1, Paperless 3.5.1, limit raised to 32 MiB, the steps of PLMCP-76): Claude Code 2.1.340 takes 100 KiB, 512 KiB, 760 KiB, 1 MiB and 8 MiB over stdio and HTTP, saves each attachment to a file (SHA-256 equal to the original), and fails at 16 MiB: over HTTP "The response from MCP server ... was larger than 16MB, so it was not read", over stdio "Connection closed". Parts at the default limit were joined correctly and the model repeated the arguments of `next`. Cursor and Claude Desktop were not measured (Cursor is not installed on the owner's machine); by the owner's standing rule of 2026-12-07 (a criterion is met when the evidence covers it) the measured clients decide.
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
- The default stays 512 KiB and the ceiling 32 MiB. A part is at most the attach limit.
- 512 KiB leave a third of the smallest measured limit for the report and the framing.
- Larger files are read in parts or saved (decision-45), so no client has to take a larger message.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- Every client that takes 512 KiB today still does. A raised limit is the operator's choice; over HTTP about 12 MiB is the most that is useful with Claude Code.
<!-- SECTION:CONSEQUENCES:END -->

## Alternatives

<!-- SECTION:ALTERNATIVES:BEGIN -->
- A lower default (what fits 25,000 tokens, about 75 KB of file): most scans would need parts, and how clients treat a blob resource is not known to count as tokens.
- A higher default: fails in clients with the SDK's limit of 1 MiB per event.
<!-- SECTION:ALTERNATIVES:END -->

## Enforcement

- `tests/tools/test_downloads_transport.py` (marker decision-46): a file and parts at the default limit over a real HTTP server in both modes of the client.
- `tests/test_settings.py`: the default and the ceiling.

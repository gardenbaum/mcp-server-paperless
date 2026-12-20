---
id: PLMCP-134
title: 'Let the OIDC layer verify the provider''s access token (GitHub #246)'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T19:11:18Z'
updated_date: '2026-12-20T19:25:20Z'
labels:
  - auth
  - oidc
milestone: m-5
dependencies: []
type: bug
ordinal: 124000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub issue #246 (reported by manojtpaulose): with Cloudflare Access as OIDC provider claude.ai must reconnect every 5 minutes. app.oidc_proxy builds OIDCProxy with verify_id_token=True; Cloudflare Access issues ID tokens with a fixed 300 s lifetime and returns no refresh token, so after 300 s the ID-token check fails and nothing refreshes it. Cloudflare's access token is itself a signed JWT (same issuer and JWKS, aud = <base URL>/auth/callback, lifetime up to 24 h, scope openid). Add an opt-in PAPERLESS_MCP_OIDC_VERIFY=access_token with a configurable PAPERLESS_MCP_OIDC_AUDIENCE (default <base URL>/auth/callback); the default stays the ID token. This changes decision-31 as carried over to decision-120, so a new decision supersedes decision-120. Mention Cloudflare Access in docs/claude-ai-connector.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 PAPERLESS_MCP_OIDC_VERIFY accepts id_token (default) and access_token; any other value refuses to start with a clear message
- [x] #2 With access_token the proxy verifies the upstream access token as a JWT against the discovery document's issuer and JWKS, with audience PAPERLESS_MCP_OIDC_AUDIENCE (default <base URL>/auth/callback) and the openid scope; no audience parameter is sent to the provider
- [x] #3 PAPERLESS_MCP_OIDC_AUDIENCE without access_token refuses to start
- [x] #4 Tests: with access_token a client signs in although the ID token has expired; an access token with a wrong audience, issuer, expiry, signature or an opaque one signs nobody in; the default still verifies the ID token
- [x] #5 A new decision supersedes decision-120 for the changed statement; README/settings docs and docs/claude-ai-connector.md describe the option and Cloudflare Access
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
1. Stub issuer: optional JWT access tokens with own claims. 2. Failing tests in test_settings/test_oidc. 3. OidcSettings.verify + audience with validation. 4. app.oidc_proxy: in access_token mode pass a JWTVerifier (discovery issuer/JWKS, audience, openid scope) instead of verify_id_token, so no audience parameter goes upstream. 5. Decision superseding decision-120; docs. 6. just check.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented with a JWTVerifier of our own (discovery issuer and JWKS, audience, openid scope) instead of OIDCProxy(audience=...), which would also send audience as an authorize/token parameter. Stub issuer can issue JWT access tokens and omit the refresh token. Decision-125 supersedes decision-120 (status set via CLI; body sections via CLI, Enforcement written in the file per CLAUDE.md exception). Backlog CLI 1.57.4 used, since 2.0.0 migrates every task file on first run (separate step). just check green: 15106 passed, diff coverage 100 %.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
PAPERLESS_MCP_OIDC_VERIFY=access_token (default id_token, unchanged) makes the OIDC layer verify the provider's signed access token against the discovery document's issuer and JWKS, with PAPERLESS_MCP_OIDC_AUDIENCE (default <base URL>/auth/callback) and the openid scope; the audience is never sent to the provider. An audience without access_token refuses to start. Fixes GitHub #246 (Cloudflare Access: 300 s ID tokens, no refresh token). Decision-125 supersedes decision-120; docs/claude-ai-connector.md has the variables and a Cloudflare Access section. Tests in test_oidc.py and test_settings.py (marker decision-125). Risk: a real Cloudflare Access app is verified manually by the reporter or owner.
<!-- SECTION:FINAL_SUMMARY:END -->

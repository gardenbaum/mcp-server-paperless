---
updated_date: '2026-12-20T19:14:49Z'
id: decision-125
title: The OIDC layer can verify the provider's access token instead of its ID token
date: '2026-12-20T19:14:30Z'
status: accepted
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
GitHub issue #246 (PLMCP-134): with Cloudflare Access (SaaS app, OIDC) as the provider, claude.ai has to sign in again about every five minutes. Decision-31, carried over unchanged through decision-36 to decision-40, decision-118 and decision-120, has the proxy verify the provider's ID token (`verify_id_token=True`) on every request. Cloudflare Access issues ID tokens with a fixed lifetime of 300 s, whatever the app's token lifetime is, and returns no refresh token in this flow, so after 300 s the check fails, nothing can refresh it, and the client is signed out. Its access token is a signed JWT of the same issuer and keys, with `aud` = `<base URL>/auth/callback`, the `openid` scope and the lifetime set in the app (up to 24 h). FastMCP's `audience` option of `OIDCProxy` would also send `audience` as a parameter of the authorization and token requests, which a provider may refuse.
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
**Supersedes decision-120.** Everything in decision-120, and what it carries over (decision-27, decision-28, decision-31, decision-32, decision-33, decision-36 to decision-40, decision-118), stays, including consequences and enforcement, except this statement of decision-31: "The proxy verifies the provider's **ID token** (`verify_id_token=True`, audience the client id, keys from the discovery document's JWKS)". It becomes:

- **What the proxy verifies is chosen by the operator.** `PAPERLESS_MCP_OIDC_VERIFY` is `id_token` (the default, unchanged: the ID token, audience the client id) or `access_token`; any other value refuses to start. With `access_token` the proxy verifies the provider's access token as a JWT with a verifier of this server (`JWTVerifier`): signature by the keys of the discovery document's `jwks_uri`, issuer the document's `issuer`, audience `PAPERLESS_MCP_OIDC_AUDIENCE` (default `<base URL>/auth/callback`, as Cloudflare Access sets it), the `openid` scope required, expiry checked. The audience is only checked, never sent to the provider: no request to the provider changes.
- `PAPERLESS_MCP_OIDC_AUDIENCE` without `PAPERLESS_MCP_OIDC_VERIFY=access_token` refuses to start (`app.check_startup`), and a blank audience is invalid. Both variables are optional `PAPERLESS_MCP_OIDC_*` variables: set alone, they turn the layer on and the start is refused until the required ones are set, as for the others.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- Providers whose ID tokens expire before the session should end and that issue no refresh token, but sign their access tokens as JWTs (Cloudflare Access), keep claude.ai connected for the access token's lifetime. Providers with opaque access tokens (Google) must stay on `id_token`: an opaque access token signs nobody in.
- With `access_token` the scope claim of the access token must name `openid`; an access token meant for another audience is refused, so a token issued for a different API of the same provider cannot sign in.
- Every existing setup keeps its behaviour: the default is unchanged.
- Whether a real Cloudflare Access app connects is verified manually by the owner or the reporter, as for decision-31.
<!-- SECTION:CONSEQUENCES:END -->


## Enforcement

- `tests/test_oidc.py` (marker decision-125): against the stub issuer issuing JWT access tokens, an ID token that has already expired and no refresh token, a client signs in with `access_token` and nothing named `audience` reaches the provider; the default `id_token` refuses the same sign-in; an access token with another or no audience, another issuer, an expired one, one without the `openid` scope, an unknown key id, a bad signature or an opaque one signs nobody in; a configured audience is checked instead of the callback; an audience without `access_token` refuses to start, naming both variables.
- `tests/test_settings.py` (marker decision-125): the default `id_token`, both variables read from the OIDC prefix, other values of `PAPERLESS_MCP_OIDC_VERIFY` and a blank audience are invalid, the verify variable alone turns the layer on.
- Everything decision-120 lists under Enforcement still runs.

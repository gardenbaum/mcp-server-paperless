---
superseded_by: decision-125
updated_date: '2026-12-20T19:14:51Z'
id: decision-120
title: >-
  Majors of the E2E reference services and the demo recorder are not raised by
  Dependabot
date: '2026-12-16T10:11:26Z'
status: superseded
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
The first run of Dependabot under decision-118 opened majors for three services of the E2E stack (Gotenberg 8.38 to 9.13, Tika 3.3.1.0 to 4.3.0-1, PostgreSQL 17 to 19) and for the demo recorder (VHS v0.12 to v2.0). The compose files of paperless-ngx 3.6.1, the reference and minimum release (decision-116), ship Gotenberg 8.38, Tika 3.3.1.0 and PostgreSQL 18. A green E2E run on a newer major would say that this server works against a stack Paperless does not ship, not that Paperless supports it, and the owner wants the stack that users run tested. A new VHS major may change the tape language of `just demo`, which no check runs. On 2026-12-16 the owner decided to hold these majors back and to bind the E2E services to the reference release.
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
**Supersedes decision-118.** Everything in decision-118 (and what it carries over) stays, except "majors one by one" no longer holds for these images:

- In `/tests/e2e`, Dependabot raises `gotenberg/gotenberg`, `apache/tika` and `postgres` by minor and patch only. A major of one of them is taken by hand, when the compose files of the reference release ship it, or by a decision of its own.
- In `/docs/demo`, Dependabot raises `charmbracelet/vhs` by minor and patch only. A major is taken by hand together with a recording of the demo that shows the tape still works.
- Every other image and package keeps the rules of decision-118.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- The majors opened on 2026-12-16 (#217, #221, #222, #223) are closed unmerged. Dependabot does not open them again while the ignore rules stand.
- When the reference release moves, its compose files are compared with `tests/e2e` by hand and a newer major of these services is raised in the same pull request. PostgreSQL 18, which 3.6.1 ships, is not taken yet: the stack stays on 17 until such a step.
- Security fixes that only come with a new major are not proposed for these images; they only run in the throwaway E2E stack and the demo recorder.
<!-- SECTION:CONSEQUENCES:END -->

## Enforcement

- `tests/quality/test_dependency_updates.py` (markers decision-118 and decision-120): the entry for `/tests/e2e` ignores the Paperless image completely and the majors of `gotenberg/gotenberg`, `apache/tika` and `postgres`; the entry for `/docs/demo` ignores the majors of `charmbracelet/vhs`; no other entry but the Python one of `/` ignores anything.
- Everything decision-118 lists under Enforcement still runs.

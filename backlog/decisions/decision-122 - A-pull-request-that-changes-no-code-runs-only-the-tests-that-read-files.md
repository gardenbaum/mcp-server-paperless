---
id: decision-122
title: A pull request that changes no code runs only the tests that read files
date: '2026-12-16T15:06:01Z'
status: accepted
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
On 2026-12-16 every pull request waited about 32 minutes for the required checks `check (3.14)` and `check (3.15)`, 25 to 31 of them for the 15 000 unit tests. Most pull requests change no code: Dependabot bumps of the Dockerfile, the E2E compose files, the demo or the actions, and the pull requests that close a Backlog task. For them the unit tests that run code cannot see a difference; only the tests that read the repository's files can (tests/quality, the decisions, the tool reference). The owner asked for faster checks and chose, on 2026-12-16, to skip the other tests for such pull requests while every required check stays required.
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
- `check (3.14)`, `check (3.15)` and `audit` stay the required checks and run on every pull request. Lock check, lint, format check, type check, import contracts, dependency hygiene and the secret scan run on every pull request.
- A pull request whose changed paths are all no code (scripts/ci_scope.py: Backlog, docs outside `docs/vendor`, Markdown at the root, LICENSE, Dockerfile, `.dockerignore`, `.trivyignore`, the E2E compose files and mail server configuration, `.github` except `workflows/ci.yml` and `tools/`, `server.json`, `glama.json`, the plugin manifests and the assets) runs `just test-files` instead of `just cov-diff`: tests/quality, tests/test_decisions.py and tests/tools/test_tools_doc.py, without coverage.
- Any other path is code, a path the script does not know included: such a pull request, and every push to main, runs every test with the coverage and diff-coverage gates.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- Such pull requests pass in a few minutes instead of half an hour. The 95 % coverage gate and the 100 % diff coverage are not measured for them; they change no measured line.
- A unit test that starts to read a file listed as no code must also put that path into the code list of scripts/ci_scope.py, or a change of that file is not tested before main. The push to main runs every test, so such a gap shows up there at the latest.
- New top-level files are code until they are listed, so the default errs towards running every test.
<!-- SECTION:CONSEQUENCES:END -->

## Enforcement

- `tests/quality/test_ci_scope.py` (marker decision-122): which paths are code, that one path of code runs every test, and that ci.yml runs `just cov-diff` unless the scope step says `files`, `just test-files` only then, and every other gate step without a condition.

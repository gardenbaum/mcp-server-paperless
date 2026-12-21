---
id: doc-2
title: AI contributor workflow
created_date: '2026-11-12T16:23:00Z'
updated_date: '2026-12-21T18:44:39Z'
type: guide
---
# AI contributor workflow

How AI sessions (local or Claude Code cloud) implement Backlog tasks in this repository. Repository rules in CLAUDE.md and the approved design (doc-1) take precedence.

## Roles and per-task flow

A controller session runs the loop and delegates; it keeps its own context small.

1. Controller: pick the next task whose dependencies are merged; `git switch -c plmcp-N-<slug>` from an up-to-date main; set the task In Progress and assign it.
2. Implementer subagent (model sonnet, worktree isolation when tasks run in parallel): read `backlog agent-instructions task-execution`, record the plan with `backlog task edit PLMCP-N --plan`, then strict TDD: every new test at every level (adapter, contract, service, tool, e2e) is run red before the code exists, then green. Append progress with `--append-notes`. The controller opens a draft PR with the first useful commit, so that CI runs from then on (owner, 2026-11-24). Local evidence: `just check`, and mutation of the changed modules by hand where it matters. No E2E or live run is made locally (owner, 2026-11-24): it runs on GitHub before a release only (decision-112): `gh workflow run e2e-full.yml --ref main` on the commit to be tagged, debugged from its logs. No pull request and no merge runs it; the full mutation run with the 80 % gate runs in the weekly workflow and is dispatched by hand at the end of each milestone.
3. Reviewer subagent (model opus, independent, sees only the diff, the task and the design): checks acceptance criteria, design, decisions and gates. Findings are Critical, Important or Minor; Critical and Important are fixed in up to three fix rounds, each verified with `just check` and the affected tests only; Minor findings that later tasks depend on are fixed now, the rest go to the task notes as deferred.
4. Controller: read `backlog agent-instructions task-finalization`, check acceptance criteria with evidence, write the final summary, set status Done, commit on the branch. Leave a Definition-of-Done item unchecked when it is not true and say why.
5. Implementer: merge origin/main and report the branch HEAD with the gate results. Controller: push, complete the PR text (mirroring the PR template), wait for the required checks and for the Codex review to complete, handle every review thread, squash-merge, delete the branch, update main. While a PR waits for CI or review, start the next independent task.

The local gates are deliberately narrower than the merge gates so agents do not wait on runs CI repeats: the 80 % mutation gate is unchanged, and decision-112 records why the live suite runs before a release only.

## GitHub from Claude Code cloud sessions

- GraphQL is blocked: `gh pr` and `gh issue` do not work. Use REST through `gh api repos/gardenbaum/mcp-server-paperless/...`.
- Review threads, auto-merge and draft state use the CCR routes: `GET .../pulls/{n}/ccr/review_threads`, `POST .../pulls/{n}/ccr/comments/{comment_id}/resolve`, `PUT .../pulls/{n}/ccr/auto_merge`.
- Merge: `gh api -X PUT repos/gardenbaum/mcp-server-paperless/pulls/{n}/merge -f merge_method=squash`.
- Branch protection on main: required checks `check (3.14)`, `check (3.15)`, `audit` (the live suite runs before a release only, and a tag publishes nothing without a passed run on its commit: decision-112); branch must be up to date; enforced for admins; linear history; all conversations resolved. Never weaken a gate without a decision (CLAUDE.md).
- The Codex bot reviews every opened PR. Fix P1 findings before merging. P2/P3 findings are fixed in the PR unless they concern only test infrastructure or docs and would take long; then reply in the thread, create a follow-up task and resolve the thread.

## When something blocks

- CI runs stuck in "queued": do not debug Actions. Re-create the commit with a fresh SHA (`git commit --amend --no-edit`), push it on a new branch, open a new PR that references the old one, close the old one.
- A merge blocked for long: continue with tasks that do not depend on it, branched from main. A task that needs the blocked code is stacked on that PR's branch; CI runs only for PRs against main, so open its PR against main too (it shows the base's changes until that merges), and merge main into the branch afterwards: a pushed branch is never rebased.

## Parallel work

At most two tasks at a time, chosen for independent dependencies and little file overlap. Hotspots every new tool touches: `tools/core.py`, `tools/_shared.py` (ANNOTATIONS), `tests/tools/__snapshots__/test_surface.ambr`, `tests/fakes/paperless.py`, `domain/ports.py`, `server.py`. After each merge, merge main into the other branch and regenerate snapshots deliberately (say so in the commit message).

## Standing rulings

- Python 3.15 stays a required check. An upstream warning that breaks 3.15 gets one narrowly scoped `filterwarnings` entry with a reason and a follow-up task to remove it.
- Registry and meta checks that could pass vacuously get a self-test with a synthetic violating provider.
- Every port added to the domain gets a FakePaperless implementation and contract tests on fake and live 3.5.1, with realistic pagination and PATCH semantics.
- Inline `# pragma` and `# type: ignore` are banned; coverage exclusions are reviewed `exclude_also` patterns in pyproject.toml.
- A gate, threshold, contract or accepted decision changes only through a new decision that supersedes it.
- Verification against the owner's own Paperless instance is the owner's job; automated tests use the E2E stack (3.5.1).
- The tool error boundary re-raises ToolError unchanged; any other exception is logged by type only and masked.
- Split FakePaperless into per-port mixins once it grows further.
- Always use the latest Backlog.md CLI (owner, 2026-11-22; on 2.x since 2026-12-21, PLMCP-138), enforced by scripts rather than memory: `just backlog-update` installs `backlog.md@latest`, lets it upgrade the data in `backlog/` (the CLI does that on its first command in the repository and records `backlog_data_version` in `config.yml`) and refreshes the managed block of CLAUDE.md and AGENTS.md non-interactively with `backlog init` on a scratch copy (`scripts/backlog_instructions.py`; only that block may change). The header of that block names the instructions version the release ships, not the CLI version, so the weekly `backlog-drift.yml` workflow installs the latest release and compares the headers and the data version with what it writes into a throwaway project; it keeps one `backlog-drift` issue open while either is behind. Cloud sessions install the latest release in the environment's setup script (`npm install -g backlog.md@latest`); run `just backlog-update` when the issue appears, review and commit the diff. Finished tasks live in `backlog/completed/`, parked ones in `backlog/archive/tasks/`.

## Global constraints (summary of doc-1)

- paperless-ngx 3.x only, API version 10; reference version and minimum 3.5.1 (decision-43). FastMCP 4.1.x. httpx2 is the only HTTP library.
- Python 3.14 baseline; CI also runs 3.15.
- Layers: entrypoints → server.py (composition root, the only module importing both tools/ and paperless/) → tools/ and paperless/ → services/ → domain/. domain imports nothing from the package and no I/O or MCP library; services import domain only; paperless imports domain, never fastmcp/mcp/services/tools; tools import services and domain, never httpx2/paperless; only paperless imports httpx2. Toolset modules in tools/ are independent.
- Every request sends `Accept: application/json; version=10` and the auth header of the current credential.
- Tools: snake_case verb-first names, title, LLM-oriented description, typed and described parameters, annotations from the central table, exactly one toolset tag, typed return model. Destructive tools take `confirm: bool = False`; services ask for the confirmation with `ConfirmationRequired.require(effect, scope=...)` and never raise it themselves, and the boundary shows the dialog (decision-44). Domain errors become ToolError with message and hint through one boundary.
- Token economy: default page size 25, max 100; content slices of 20 000 characters; aggregated fetches capped with `truncated`.
- Logging to stderr only; never document content, tokens or full query text at INFO or above.
- Tests: fakes over mocks, `unittest.mock` and patching banned; seams are constructor injection and the httpx2 transport. Adapter requests and responses are validated against the vendored OpenAPI schema. Branch coverage ≥ 95 % overall, 100 % on changed lines; mutation score ≥ 80 % on services/ and paperless/ (enforced from PLMCP-21).
- Everything in the repository is in English. Commit messages end with the Co-Authored-By trailer.

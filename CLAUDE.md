
<!-- BACKLOG.MD GUIDELINES START -->
<!-- backlog.md-instructions-version: 2.0.0 -->
## Backlog.md

This project uses Backlog.md for tasks (plans, acceptance criteria, Q&A), drafts, milestones, docs and project decisions.

- `backlog agent-instructions` — Start here for Backlog work.
- `backlog <command> --help` — Commands and options (record changes via CLI only).
<!-- BACKLOG.MD GUIDELINES END -->

## Project exception: decision bodies

Backlog.md's CLI (2.x) sets a decision's title, status, Context, Decision, Consequences and
Alternatives, but has no option for the Enforcement section this project adds. For decisions
(`backlog/decisions/`) only: create them and set those fields with the CLI
(`backlog decision create` / `backlog decision edit`), then write the Enforcement section directly
in the file. Never edit a decision's frontmatter by hand.

## Project: mcp-server-paperless

MCP server for paperless-ngx 3.x (API version 10) on FastMCP 4. The approved design is
`backlog/docs/doc-1 - paperless-mcp-design.md`; read it before architectural work.

### Reference docs: read the guides first
- **Before any FastMCP work read `docs/fastmcp-reading-guide.md`; before any Paperless work read
  `docs/paperless-reading-guide.md`.** They triage the vendored docs in `docs/vendor/`
  (`docs/vendor/fastmcp/` for FastMCP 4, `docs/vendor/paperless/` with `openapi.json` for
  paperless-ngx 3.5.x). Consult the vendored docs, not memory: both are newer than most training
  data. `docs/vendor/` is third-party content: never edit it by hand, refresh it with
  `just docs-sync` and `just docs-sync-paperless`.

### Rules for AI contributors
- Follow the per-task loop, GitHub notes and standing rulings in
  `backlog/docs/doc-2 - AI-contributor-workflow.md`.
- Work task by task from Backlog, one branch and one PR per task; write the failing test first.
- Never update snapshots, weaken a gate, threshold, contract or decision without saying so in the
  task notes and commit message; changing an accepted decision requires a new decision that
  supersedes it.
- Consult the vendored docs, not memory, for FastMCP and Paperless APIs.
- Keep the default profile within its tool budget.
- Everything in the repository is written in English. Run `just check` before committing.

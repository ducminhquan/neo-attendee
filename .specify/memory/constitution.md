<!--
Sync Impact Report
- Version change: template → 1.0.0 (initial ratification)
- Principles added: I–VI (all new)
- Sections added: Development Workflow, Quality Gates, Governance
- Templates checked: plan-template.md (Constitution Check reads this file) ✅,
  spec-template.md ✅, tasks-template.md ✅ — no edits needed
- Follow-ups: none
-->

# Neo Attendee Constitution

Neo Attendee is a fork of Attendee: a Django app, shipped as one Docker image, that runs
meeting bots (Zoom, Google Meet, Teams, Webex) behind a REST API. Postgres and Redis are
the only external services. These principles describe rules the repository already
enforces or that the team has agreed to adopt. They govern `/speckit-plan` and
`/speckit-analyze`.

## Core Principles

### I. Public API compatibility
The REST API is a contract with customers. Changes MUST be backward compatible: add
fields and endpoints, do not rename or remove them, do not change response shapes or
status codes of existing endpoints. Every API change MUST update `docs/openapi.yml` in the
same PR. A breaking change needs a `!` in the commit/PR title and an explicit migration
note in the spec.

### II. Platform isolation
Platform-specific code lives in its own adapter (`bots/*_bot_adapter/`) behind the shared
`BotAdapter` interface. A change for one platform MUST NOT alter behaviour on another
platform unless the spec says so. Web navigation configs
(`bots/web_bot_adapter/navigation_configs/`) follow their own rules: never delete an
attribute, bump `x` when adding attributes and `y` when changing them, and keep every
config signed. CI checks all three.

### III. Tests for risky logic
Logic with a branch, a loop, a parser, money, credentials or security MUST ship with a
test in the existing Django test suites (`python manage.py test`, tagged per platform).
Bug fixes start with a test that reproduces the bug. Tests MUST NOT be skipped or
disabled to get CI green.

### IV. Data and secrets safety
Database migrations MUST be reversible or state why they are not, and MUST be safe to
run while old bots are still running. Credentials are stored encrypted
(`credentials_encryption_utils.py`) and read from environment variables documented in
`docs/environment-variables.md`; secrets never enter the repo, logs or webhooks.

### V. Simplicity first
Write only what the task needs: reuse what the codebase, the standard library or an
installed dependency already provides before adding code or dependencies. No speculative
abstractions. Validation, error handling, security and accessibility are never cut to
make code shorter.

### VI. Conventional history and versioning
Commit messages and PR titles follow Conventional Commits (commitizen,
`cz_conventional_commits`). `version.json` is bumped to match the PR title: `feat` →
minor, `fix`/`perf` → patch, `!` → major, anything else → no bump.

## Development Workflow

- New features and non-trivial changes go through Spec Kit:
  `/speckit-specify` → (`/speckit-clarify`) → `/speckit-plan` → `/speckit-tasks` →
  (`/speckit-analyze`) → `/speckit-implement`. Specs live in `specs/NNN-short-name/`.
- Small bug fixes, dependency bumps and docs-only changes may skip the spec, but still
  follow Principles I–VI.
- Before opening a PR, run `/ponytail-review` on the change and resolve every
  "must fix" finding or note in the PR why it does not apply.

## Quality Gates

A PR is mergeable only when:
- `ruff check` and `ruff format --check` pass (pre-commit runs both).
- The CI test matrix (zoom, google_meet, teams_and_zoom_web, others) passes.
- The PR title passes the Conventional Commits check and `version.json` matches it.
- Navigation config version and signature checks pass, when configs changed.

## Governance

This constitution takes precedence over other practice documents in this repository.
Amend it through a PR that updates this file, explains the reason, and bumps the version:
MAJOR for removing or redefining a principle, MINOR for adding one, PATCH for wording.
Reviewers check compliance with these principles; any exception is recorded in the plan's
Complexity Tracking table.

**Version**: 1.0.0 | **Ratified**: 2026-12-19 | **Last Amended**: 2026-12-19

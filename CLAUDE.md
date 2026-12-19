# Neo Attendee: working rules for coding agents

Read `.specify/memory/constitution.md` first. It holds the project's principles.

## Commits
- Every commit message follows Conventional Commits (commitizen `cz_conventional_commits`):
  `type(scope)!: subject`, types `feat fix perf refactor docs test build ci chore style revert`.
- Run `pre-commit install` once per checkout; the commit-msg hook rejects other messages.
- PR titles use the same format, and `version.json` is bumped to match (`feat` minor,
  `fix`/`perf` patch, `!` major, others none).

## Spec Kit
- New features: `/speckit-specify` → `/speckit-clarify` (optional) → `/speckit-plan` →
  `/speckit-tasks` → `/speckit-analyze` (optional) → `/speckit-implement`.
- Specs live in `specs/NNN-short-name/` and are committed with the code.
- Small bug fixes and docs-only changes may skip the spec.

## Review
- Ponytail is enabled for this project in `.claude/settings.json` (trust the repo's
  plugin marketplace when Claude Code asks).
- Run `/ponytail-review` before opening a PR; `/ponytail-audit` for a whole-repo pass.

## Commands
- Lint: `ruff check --fix && ruff format`
- Tests: `python manage.py test` (CI runs it in Docker, see `.github/workflows/ci.yml`)

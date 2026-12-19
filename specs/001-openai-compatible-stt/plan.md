# Implementation Plan: Speech-to-text through any OpenAI-compatible API

**Branch**: `claude/project-thread-xqsbhj` | **Date**: 2026-12-19 | **Spec**: [spec.md](spec.md)

## Summary

Extend the existing `openai` transcription provider instead of adding a new one. OpenAI
credentials gain an optional `base_url`; when present it overrides `OPENAI_BASE_URL` for that
project. The `openai.model` setting becomes a free string. A new optional env var
`OPENAI_BASE_URL_PREFIX_ALLOWLIST` limits which base URLs can be saved or called. No
migration: credentials are an encrypted JSON blob.

## Technical Context

**Language/Version**: Python 3 / Django (existing app)
**Primary Dependencies**: requests, jsonschema, DRF (all already installed)
**Storage**: Postgres `Credentials` row, encrypted JSON (`get_credentials`/`set_credentials`)
**Testing**: `python manage.py test` (Django TestCase / TransactionTestCase)
**Target Platform**: Linux server in Docker
**Project Type**: web service (REST API + server-rendered settings UI)
**Performance Goals**: no change; one HTTP call per utterance as today
**Constraints**: backward-compatible API (Principle I); no new dependency (Principle V)
**Scale/Scope**: ~5 source files, 3 docs, 1 template, tests

## Constitution Check

| Principle | Status |
|-----------|--------|
| I. Public API compatibility | PASS. Only relaxes `openai.model` (enum → string) and adds an optional credential field. `docs/openapi.yml` updated in the same PR. Commit type `feat` (no `!`). |
| II. Platform isolation | PASS. Transcription only; no adapter touched. |
| III. Tests for risky logic | PASS. URL validation/allowlist (security) and base URL selection (branch) get tests in `bots/tests/`. |
| IV. Data and secrets safety | PASS. No migration. Base URL stored inside encrypted credentials; API key never logged; new env var documented in `docs/environment-variables.md`. |
| V. Simplicity first | PASS. Reuses provider, credential type, request code and the allowlist pattern of `url_is_allowed_for_voice_agent`. |
| VI. Conventional history | PASS. PR title `feat(transcription): ...`, `version.json` minor bump. |

Post-design re-check: unchanged, all PASS.

## Project Structure

### Documentation (this feature)

```text
specs/001-openai-compatible-stt/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/openai-transcription.md
├── checklists/requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
bots/
├── transcription_utils.py              # + openai_base_url_validation_error(), resolve base URL
├── tasks/process_utterance_task.py     # get_transcription_via_openai uses per-project base URL
├── serializers.py                      # openai.model: free string with examples
├── projects_views.py                   # save/validate base_url for OPENAI credentials
├── templates/projects/partials/openai_credentials.html   # Base URL input + display
└── tests/test_openai_compatible_stt.py # new tests
docs/
├── transcription.md
├── environment-variables.md
└── openapi.yml
version.json                            # minor bump
```

**Structure Decision**: Single Django app, existing layout.

## Complexity Tracking

None.

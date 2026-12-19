# Tasks: Speech-to-text through any OpenAI-compatible API

**Input**: Design documents from `specs/001-openai-compatible-stt/`
**Tests**: Required (Principle III: URL validation is security logic).

## Phase 1: Foundational

- [x] T001 Add `OPENAI_DEFAULT_BASE_URL`, `openai_base_url_validation_error(url)` and `get_openai_base_url(credentials)` in `bots/transcription_utils.py`
- [x] T002 [P] Unit tests for validation and base URL resolution in `bots/tests/test_openai_compatible_stt.py`

## Phase 2: User Story 1 + 2 — per-project endpoint, free model (P1)

- [x] T003 [US1] Use `get_openai_base_url` and call-time validation in `get_transcription_via_openai` (`bots/tasks/process_utterance_task.py`)
- [x] T004 [US1] Relax `openai.model` to a non-empty string with examples in `bots/serializers.py`; keep `get_openai_model_enum` for examples
- [x] T005 [US1] Accept and validate optional `base_url` for OPENAI credentials in `bots/projects_views.py`
- [x] T006 [US1] Base URL input and display in `bots/templates/projects/partials/openai_credentials.html`
- [x] T007 [US1] Tests: request goes to custom URL, trailing slash, arbitrary model accepted, credentials view saves/clears base URL
- [x] T008 [US2] Confirm existing OpenAI tests pass unchanged (adapt only the enum-rejection test, if any, to the new rule)

## Phase 3: User Story 3 — allowlist (P2)

- [x] T009 [US3] Tests: disallowed URL rejected on save, stored disallowed URL not called

## Phase 4: Polish

- [x] T010 [P] Update `docs/transcription.md`, `docs/environment-variables.md`, `docs/openapi.yml`
- [x] T011 Bump `version.json` (minor)
- [x] T012 `ruff check --fix && ruff format`; run tests

## Dependencies
T001 → T003, T005; T002 with T001; T004–T006 parallel after T001; docs any time.

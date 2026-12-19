# Feature Specification: Speech-to-text through any OpenAI-compatible API

**Feature Branch**: `claude/project-thread-xqsbhj`

**Created**: 2026-12-19

**Status**: Draft

**Input**: User description: "Hỗ trợ chép lời (STT) qua mọi server có API tương thích OpenAI (/v1/audio/transcriptions: vLLM, faster-whisper-server/Speaches, LocalAI, Groq...) theo từng project. Mở rộng provider \"openai\" hiện có: credentials OpenAI của project có thêm trường Base URL tùy chọn (ưu tiên hơn biến môi trường OPENAI_BASE_URL); model trong transcription_settings.openai nhận tên model tùy ý để dùng được model của server tương thích; biến môi trường tùy chọn OPENAI_BASE_URL_PREFIX_ALLOWLIST giới hạn base URL được phép (chống SSRF), không đặt thì cho phép tất cả. Không đổi hành vi với project không đặt base URL."

## Context

Today the OpenAI transcription provider can only point at another server through two
instance-wide environment variables (`OPENAI_BASE_URL`, `OPENAI_MODEL_NAME`). One instance
therefore serves one compatible endpoint and one extra model name, and changing them needs a
redeploy. Teams that self-host Whisper-class models (vLLM, Speaches/faster-whisper-server,
LocalAI) or use hosted compatible APIs (Groq, Together, Azure-style proxies) cannot choose
their endpoint per project.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Transcribe a meeting with a self-hosted compatible server (Priority: P1)

A project admin opens Settings > Credentials, edits the OpenAI credentials and enters an API
key plus a base URL such as `https://stt.internal.example/v1`. They then create a bot with
`transcription_settings.openai.model` set to the model their server serves (for example
`Systran/faster-whisper-large-v3`). The bot's utterances are sent to their server and the
transcript appears like any other OpenAI transcript.

**Why this priority**: This is the whole feature: per-project endpoint and free model name.

**Independent Test**: Save credentials with a base URL, create a bot with a non-OpenAI model
name, process an utterance against a mocked endpoint and check the request URL, model and the
stored transcript.

**Acceptance Scenarios**:

1. **Given** OpenAI credentials with base URL `https://stt.example/v1`, **When** an utterance is transcribed, **Then** audio is posted to `https://stt.example/v1/audio/transcriptions` with the project's API key and the requested model.
2. **Given** a base URL entered with a trailing slash, **When** it is used, **Then** the request URL has no double slash.
3. **Given** any project, **When** a bot is created with `openai.model` set to a name outside the OpenAI list, **Then** the API accepts it.

---

### User Story 2 - Existing OpenAI projects keep working unchanged (Priority: P1)

A project whose OpenAI credentials hold only an API key keeps calling the instance default
endpoint (`OPENAI_BASE_URL` if set, else `https://api.openai.com/v1`) exactly as before.

**Why this priority**: Backward compatibility is a constitution rule (Principle I).

**Independent Test**: Run the existing OpenAI provider tests unchanged; they pass.

**Acceptance Scenarios**:

1. **Given** credentials without a base URL and no env var, **When** transcribing, **Then** the request goes to `https://api.openai.com/v1/audio/transcriptions`.
2. **Given** credentials without a base URL and `OPENAI_BASE_URL` set, **When** transcribing, **Then** the env var endpoint is used.

---

### User Story 3 - Operator restricts which endpoints projects may use (Priority: P2)

A platform operator running a multi-tenant instance sets `OPENAI_BASE_URL_PREFIX_ALLOWLIST`
to a comma-separated list of URL prefixes. Projects can only save, and only call, base URLs
that start with one of them, so tenants cannot make the server call internal addresses.

**Why this priority**: Prevents server-side request forgery on shared instances; self-hosted
single-tenant installs do not need it.

**Independent Test**: With the allowlist set, saving a disallowed base URL is rejected, and a
stored disallowed URL is not called at transcription time.

**Acceptance Scenarios**:

1. **Given** the allowlist `https://api.groq.com/`, **When** an admin saves base URL `http://169.254.169.254/`, **Then** the save is rejected with a clear message.
2. **Given** a stored base URL that is no longer allowed, **When** an utterance is transcribed, **Then** no request is sent and the utterance fails with a credentials-invalid reason.
3. **Given** the allowlist is not set, **When** any http(s) base URL is saved, **Then** it is accepted.

### Edge Cases

- Base URL that is not an http or https URL (e.g. `ftp://x`, `localhost:8000`): rejected on save.
- Empty base URL field: treated as "not set"; the instance default applies.
- Editing credentials and clearing the base URL: the project returns to the instance default.
- Compatible server returns 401: utterance fails with credentials-invalid, as today.
- Compatible server returns a body without `text`: transcript is empty, as today.
- Model names that enable OpenAI-specific behaviour (`gpt-4o-transcribe-diarize`) keep that behaviour regardless of base URL.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: OpenAI credentials MUST accept an optional base URL alongside the API key, stored encrypted with the rest of the credentials.
- **FR-002**: When a project's OpenAI credentials have a base URL, transcription requests MUST use it instead of `OPENAI_BASE_URL` and the built-in default.
- **FR-003**: When no base URL is stored, behaviour MUST be identical to today.
- **FR-004**: `transcription_settings.openai.model` MUST accept any non-empty model name; the known OpenAI model names stay documented as examples.
- **FR-005**: Saving a base URL MUST be rejected unless it is an absolute http or https URL.
- **FR-006**: If `OPENAI_BASE_URL_PREFIX_ALLOWLIST` is set, saving a base URL outside the listed prefixes MUST be rejected, and a stored base URL outside them MUST NOT be called.
- **FR-007**: The credentials page MUST show the configured base URL (it is not secret) and let the admin set, change or clear it.
- **FR-008**: `docs/transcription.md`, `docs/environment-variables.md` and `docs/openapi.yml` MUST describe the new field, the relaxed model rule and the allowlist variable.

### Key Entities

- **OpenAI credentials (per project)**: API key (required, secret) and base URL (optional, not secret).
- **OpenAI transcription settings (per bot)**: model (free text), prompt, language, response format, chunking strategy — unchanged apart from the model rule.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An admin can switch a project to a compatible STT server in under 2 minutes, without a redeploy.
- **SC-002**: Two projects on one instance can transcribe through two different endpoints at the same time.
- **SC-003**: 100% of the existing OpenAI transcription tests pass without modification of their expectations.
- **SC-004**: With the allowlist set, 0 requests are made to endpoints outside it.

## Assumptions

- Compatible servers implement the multipart `POST {base}/audio/transcriptions` endpoint and return JSON with a `text` field; the base URL therefore includes the version path (e.g. `/v1`).
- An API key stays required; servers that need none accept any placeholder value.
- Only the per-utterance (batch) OpenAI path exists today; realtime/streaming STT and async whole-recording transcription are out of scope.
- Relaxing the model enum widens what the API accepts and does not break existing clients; a wrong model name now fails at transcription time with the provider's error, which is already recorded on the utterance.
- `OPENAI_MODEL_NAME` keeps its role as the default model when a bot does not set one.

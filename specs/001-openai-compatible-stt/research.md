# Research: OpenAI-compatible STT

## R1. New provider vs. extending `openai`
- **Decision**: Extend `openai` (credentials + relaxed model).
- **Rationale**: Compatible servers speak the exact same request/response. A new provider would need new enum values in `TranscriptionProviders` and `Credentials.CredentialTypes`, a migration, new UI and dispatch code for identical logic.
- **Alternatives**: `openai_compatible` provider key — rejected as duplication (Principle V).

## R2. Where the base URL lives
- **Decision**: Inside the project's OpenAI credentials JSON (`{"api_key", "base_url"}`).
- **Rationale**: Credentials are already per project, encrypted, editable in the UI and deleted/rotated by existing tooling. Endpoint and key belong together (a Groq key is useless against OpenAI).
- **Alternatives**: Per-bot `transcription_settings.openai.base_url` — rejected: lets any API caller point the server at arbitrary URLs per request and separates URL from its key.

## R3. Model validation
- **Decision**: `openai.model` is `{"type": "string", "minLength": 1, "examples": [...]}`.
- **Rationale**: Serializer validation has no project context, so it cannot know whether the project uses a custom endpoint. Compatible servers use arbitrary names (`whisper-large-v3`, `Systran/faster-whisper-large-v3`). A wrong name surfaces as a provider 4xx, already recorded on the utterance failure data.
- **Alternatives**: Validate in `create_bot` with project context — more code paths (create bot, patch, async transcription) for little gain.

## R4. SSRF protection
- **Decision**: Optional `OPENAI_BASE_URL_PREFIX_ALLOWLIST` (comma-separated prefixes), checked on save and before each request; scheme must be http/https.
- **Rationale**: Same pattern as `VOICE_AGENT_URL_PREFIX_ALLOWLIST`; unset keeps self-hosted installs simple, multi-tenant operators can lock it down. Checking at call time covers rows saved before the allowlist was set.
- **Alternatives**: Block private IP ranges — DNS rebinding makes it unreliable and it would block the main self-hosted use case.

## R5. Compatible server API
- **Decision**: Keep the request as is: multipart `file`, `model`, optional `prompt`, `language`, `response_format`, `chunking_strategy`; read `text`.
- **Rationale**: vLLM, Speaches/faster-whisper-server, LocalAI and Groq all implement `POST /v1/audio/transcriptions` with these fields and return `{"text": ...}` for the default `json` format.

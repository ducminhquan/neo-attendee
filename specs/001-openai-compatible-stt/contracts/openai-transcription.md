# Contracts

## REST API: `transcription_settings.openai.model`
Before: enum `gpt-4o-transcribe | gpt-4o-mini-transcribe | gpt-4o-transcribe-diarize | gpt-transcribe` (+ `OPENAI_MODEL_NAME`).
After: any non-empty string; the four names listed as `examples`. Every previously valid request stays valid.

## Settings UI: POST create-credentials, `credential_type=OPENAI`
Form fields: `api_key` (required), `base_url` (optional).
- 400 `Missing required credentials data` when `api_key` empty (unchanged).
- 400 with a message when `base_url` is not http(s) or not allowed by the allowlist.

## Outbound call
`POST {effective_base}/audio/transcriptions`, header `Authorization: Bearer <api_key>`, multipart body unchanged.
If the stored `base_url` fails validation at call time: no request, failure reason `credentials_invalid`.

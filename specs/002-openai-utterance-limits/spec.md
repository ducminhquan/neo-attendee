# Feature Specification: Shorter utterances for OpenAI-compatible transcription

**Feature Branch**: `002-openai-utterance-limits`
**Created**: 2026-12-24
**Status**: Implemented
**Input**: Quân (2026-12-24, during a live Google Meet test): "Anh muốn bản ghi, tóm tắt, sơ đồ, được cập nhật realtime
trong lúc họp, giống y như Meeting Plus." Meeting Plus Server reads the transcript while the bot records, but the bot
only sends a speaker's audio for transcription after 3 s of silence or when the 19.2 MB buffer fills (100–300 s), so a
long turn shows up minutes late.

## User Scenarios & Testing

### User Story 1 - Transcript appears within seconds (P1)
A client that uses an OpenAI-compatible STT server (for example neo-sherpa-openai-stt) creates a bot with
`transcription_settings.openai.silence_duration_seconds = 0.7` and `max_utterance_seconds = 15`, the values the
personal Meeting Plus app uses. Each speaker's audio is sent after 0.7 s of silence or every 15 s of continuous speech.

**Acceptance Scenarios**:
1. **Given** both settings, **When** a participant speaks for 40 s without pausing, **Then** three utterances are
   sent (15 s, 15 s, 10 s) instead of one after the turn ends.
2. **Given** no settings, **Then** behaviour is unchanged (3 s silence, 19.2 MB buffer).
3. **Given** another provider (Deepgram, Sarvam…), **Then** the OpenAI settings are ignored.
4. **Given** values out of range (silence < 0.3 s or > 10 s, max < 5 s or > 300 s), **Then** bot creation is
   rejected with a validation error.

## Requirements
- **FR-001**: `transcription_settings.openai.silence_duration_seconds` (number, 0.3–10) sets the silence limit of
  `PerParticipantNonStreamingAudioInputManager` for the OpenAI provider.
- **FR-002**: `transcription_settings.openai.max_utterance_seconds` (integer, 5–300) sets its buffer size limit to
  `seconds × per-participant sample rate × 2 bytes`.
- **FR-003**: Defaults and other providers are unchanged.

## Notes
- A hard cut every N seconds can split a word; 15 s matches the personal app and keeps each request within
  neo-sherpa-openai-stt's whole-utterance decoding window (≤ 20 s).
- More, shorter requests raise STT load; the setting is per bot, so only live-use bots pay it.

## Tasks
- [x] T001 Settings accessors and JSON schema.
- [x] T002 Bot controller uses them for the OpenAI provider.
- [x] T003 Tests: defaults, OpenAI values, other providers, schema ranges.

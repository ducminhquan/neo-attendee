# Implementation Plan: Find shared microphones and tell their voices apart

**Branch**: `claude/project-thread-j9x825` | **Date**: 2026-12-25 | **Spec**: [spec.md](spec.md) | **Research**: [research.md](research.md)

## Summary
Ask the transcription server for the voices in each utterance (`diarized_json` with `include[]=speaker_embeddings`),
keep them on the utterance while the meeting is transcribed, and group them per account whenever the transcript is read.
More than one group means a shared microphone.

## Technical Context
**Dependencies**: numpy, already installed. **Storage**: `Utterance.voices` (JSON, null), migration `0105`. **Testing**:
Django tests with the server's answers mocked; measurements in research.md.

## Design
- `bots/voices.py` has all of it: `tell_apart` (vectors to voice numbers), `label` (recording to transcript parts),
  `settle` (final numbers in, vectors out).
- Grouping runs on read, not on write: numbers always come from everything said so far, and there is no state to keep in
  step with late or retried utterances.
- Accounts are grouped by participant name, so who joins again keeps the numbers.
- `RecordingManager` calls `settle` when the transcription completes or fails. An utterance that arrives later stores no
  vectors.
- A server that answers 400 is asked again without the extra fields.

## Constitution Check
| Principle | Status |
|-----------|--------|
| I. Public API compatibility | PASS. One optional setting, one new nullable field; `transcription` is unchanged. |
| II. Platform isolation | PASS. No bot code. |
| III. Tests for risky logic | PASS. Grouping, numbering, deletion of vectors and server fallback are tested. |
| IV. Data and secrets safety | PASS. Nullable column. Vectors leave the database with the end of the transcription and never enter an answer or a log. |
| V. Simplicity first | PASS. One module, no new package, no new service. |
| VI. Conventional history | PASS. `feat(transcription): ...`, 1.121.0. |

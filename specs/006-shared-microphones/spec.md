# Feature Specification: Find shared microphones and tell their voices apart

**Feature Branch**: `claude/project-thread-j9x825`
**Created**: 2026-12-25
**Status**: Implemented
**Input**: Quân (2026-12-25): "Mình có tự detect được đâu là mic chung của phòng họp không, thì áp dụng tách người nói
vào đó." In the Teams meeting of 2026-12-24, 87% of the talk came from one account, a meeting room, so nobody can tell who
said what.

## User Scenarios & Testing

### User Story 1 - The room's people are told apart (P1)
A client creates a bot with `transcription_settings.openai.detect_shared_microphones = true`. Five people sit in a room
behind one account, three others join with their own. The transcript says which of the five spoke, and in an utterance
with two of them, who said which part. Nobody says beforehand which account is the room.

1. **Given** an account with two or more people, **When** each has spoken clearly for 20 s in two utterances, **Then** its
   entries have `voices`, numbered from 1 in the order they first spoke, also for what was said before.
2. **Given** an account with one person, **Then** `voices` is null, whatever the length of the meeting.
3. **Given** the meeting is running, **When** the client polls with `updated_after`, **Then** voices are told apart with
   everything said so far.

### User Story 2 - No trace of the voices (P1)
A vector that describes a voice is personal data.

1. **Given** the transcription ends, completes or fails, **Then** no vector is left in the database.
2. **Then** no vector is ever in an API answer, a webhook or a log.

### Edge cases
- The server cannot do it (400, or an answer without vectors): the utterance is transcribed as before.
- The room leaves and joins again as a new participant: same name, same numbers.
- Two people who both call themselves "Guest": two voices of "Guest".
- "Dạ", a cough, a visitor who says one sentence: goes to the voice it sounds most like, never makes a new one.
- Telling apart fails: logged, the transcript stays.

## Requirements
- **FR-001** `transcription_settings.openai.detect_shared_microphones` (boolean, default false). Off: nothing changes.
- **FR-002** Transcript entries gain `voices`: null, or a list of `{voice, start_ms, end_ms, text}`. `transcription` keeps
  its shape. Webhooks are unchanged.
- **FR-003** Only the sound decides which account is shared, not its name or its share of the talk.
- **FR-004** Real-time transcription only; async transcriptions are unchanged.

## Success criteria
- **SC-001** On the accounts of `research.md`: no single person split, every real meeting room found, and at least nine in
  ten of the simulated ones.
- **SC-002** The transcript endpoint takes at most 0.2 s more for a two-hour room.

## Out of scope
Names for the voices (the client's job), recognising a person across meetings, the dashboard's transcript.

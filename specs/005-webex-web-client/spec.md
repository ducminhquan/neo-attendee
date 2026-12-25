# Feature Specification: Join Webex through the browser

**Feature Branch**: `005-webex-web-client`
**Created**: 2026-12-25
**Status**: Implemented
**Input**: Quân (2026-12-25): "Đánh giá xem có thể hỗ trợ thêm 1 option là Webex qua headless browser không?", then
"Chắc ok, bắt tay làm webex đi."

## Context

Today a Webex bot runs the Webex Browser SDK as a guest of a Webex organization. That needs a Service App that a full
admin of the organization has approved, and Webex does not give such guests the meeting chat. The people who host our
meetings can already let a guest in from a browser with nothing but the link. This feature lets the bot do the same: it
opens the meeting link in Chrome, types its name and asks to join, as the Teams and Google Meet bots do.

## User Scenarios & Testing

### User Story 1 - Join with only the link (P1)
A user without a Webex Service App creates a bot with a Webex link. The bot shows up in the lobby under its own name, is
admitted by the host, and records the meeting.

**Independent Test**: in a project with no Service App, create a bot for a scheduled Webex meeting and admit it.

**Acceptance Scenarios**:
1. **Given** no authorized Service App and no `webex_settings`, **When** a bot is created, **Then** it joins through the
   browser instead of being rejected.
2. **Given** an authorized Service App and no `webex_settings`, **Then** the bot joins with the SDK, as before.
3. **Given** the lobby, **Then** the bot reports the waiting room and leaves after the configured timeout.
4. **Given** the bot is admitted, **Then** its microphone and camera are off and the recording starts.

### User Story 2 - Transcript with speakers (P1)
**Acceptance Scenarios**:
1. **Given** participants speaking, **Then** the transcript names who spoke.
2. **Given** participants joining and leaving, **Then** participant events are recorded.

### User Story 3 - Chat (P2)
**Acceptance Scenarios**:
1. **Given** a message to everyone, **When** a participant sends it, **Then** it is saved with its sender.
2. **Given** a joined bot, **When** the API sends a chat message, **Then** everyone in the meeting sees it.

### User Story 4 - Choose the method (P2)
**Acceptance Scenarios**:
1. **Given** `webex_settings.join_method = "web_client"`, **Then** the browser is used even when a Service App exists.
2. **Given** `webex_settings.join_method = "sdk"` and no authorized Service App, **Then** creation fails with the
   existing error.
3. **Given** another value, **Then** creation fails with a validation error.

### Edge Cases
- The meeting requires sign-in, or the host's organization refuses guests: the bot stops and reports it.
- Webex shows a CAPTCHA: the bot stops and reports it. It never tries to solve one.
- The link is wrong or the meeting is over: reported as meeting not found.
- The network blocks Webex media: the join fails and is retried, then reported.
- The host denies or removes the bot, or ends the meeting.

## Requirements

- **FR-001**: `webex_settings.join_method` MUST accept `sdk` and `web_client`. When it is absent the bot MUST use the SDK if
  the project has an authorized Service App and the browser otherwise.
- **FR-002**: The bot MUST join as an unsigned guest through Webex's own web page. It MUST NOT use OAuth credentials that
  belong to Cisco's web client, nor call Webex's sign-in services by itself.
- **FR-003**: The bot MUST join under the bot's name with microphone and camera off.
- **FR-004**: The bot MUST stop, and say why, on a CAPTCHA, a sign-in requirement, a denial and a missing meeting.
- **FR-005**: The bot MUST record, and provide mixed audio, per participant audio, participants and speech events in the
  same formats as the other web bots.
- **FR-006**: The bot MUST read and send messages to everyone in the meeting chat.
- **FR-007**: The SDK path and all other platforms MUST NOT change.

## Success Criteria

- **SC-001**: With only a link, a bot joins a real meeting of our own organization and produces a recording and a
  transcript with speaker names.
- **SC-002**: A chat message goes each way in that meeting.
- **SC-003**: All existing Webex tests pass unchanged, except the one that says a Service App is always required.

## Assumptions

- The organization hosting the meeting allows guests. If it does not, only the SDK path can help.
- Webex can change its page at any time; as with Teams and Google Meet, that can break the bot until it is updated.

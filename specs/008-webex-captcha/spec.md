# Feature Specification: Let a person answer Webex's CAPTCHA

**Feature Branch**: `claude/project-thread-k2h7uw` (spec 008)
**Created**: 2026-12-28
**Status**: Implemented, one live check open (T010)
**Input**: Quân (2026-12-28), with the link of a personal room: "Thử link này xem, có captcha ko? Tìm cách gửi captcha
để người dùng tự nhập được không?"

## Context

Webex shows guests of some meetings, such as that personal room, a picture with a few characters to type before it lets
them enter their name. Spec 005 made the bot stop there. That also didn't work as intended: the bot didn't recognize this
CAPTCHA, waited until it gave up, and reported that the join form was missing.

A CAPTCHA asks for a person, and there is one: whoever sent the bot. This feature shows them the picture, and types what
they answer.

## User Scenarios & Testing

### User Story 1 - Answer on the bot's page (Priority: P1)
Someone sends a bot to a meeting that has a CAPTCHA and opens the bot's page. The picture appears there. They type the
characters, and the bot goes on to the meeting.

**Why this priority**: without it, the bot can't join these meetings at all.

**Independent Test**: send a bot to a personal room with a CAPTCHA, and answer on the bot's page.

**Acceptance Scenarios**:
1. **Given** a bot that Webex shows a CAPTCHA, **When** someone has its page open, **Then** the picture and a field appear
   without reloading the page.
2. **Given** the picture, **When** they type the right characters, **Then** the bot enters its name and asks to join.
3. **Given** the picture, **When** they type wrong characters, **Then** the page says so and shows the next picture.
4. **Given** a picture that can't be read, **When** they ask for another, **Then** a new one appears.
5. **Given** someone is typing, **When** the page updates itself, **Then** what they typed stays.

### User Story 2 - Answer from another application (Priority: P2)
An application that creates bots, such as Meeting Plus, shows the CAPTCHA to its own users and passes on their answer.

**Why this priority**: most people work in such an application and never see the bot's page.

**Independent Test**: read and answer the CAPTCHA with an API key alone.

**Acceptance Scenarios**:
1. **Given** a bot with a CAPTCHA, **When** the application asks for it, **Then** it gets the picture, whether the last
   answer was wrong, and until when the bot waits.
2. **Given** a bot without one, **Then** the answer says that there is none.
3. **Given** an answer to a picture that has been replaced since, **Then** it is refused, and not typed under the new one.
4. **Given** a key of another project, **Then** the bot is not found.

### Edge Cases
- Nobody answers: the bot gives up after its waiting room timeout and reports "blocked by captcha", as it does today.
- The bot is told to leave while it waits: it leaves.
- The meeting also needs a password that the link doesn't have: reported as today, without asking anyone for the CAPTCHA.
- Webex doesn't react to an answer: the picture is shown again.
- Two people answer at once: the first answer counts.

## Requirements

- **FR-001**: The bot MUST recognize the CAPTCHA in front of the join form, and wait for a person to answer it.
- **FR-002**: The bot MUST NOT solve a CAPTCHA, nor pass it to anything that does. Only people with access to the bot's
  project MUST be able to see and answer it.
- **FR-003**: The bot's page MUST show the picture, take the answer, and offer another picture.
- **FR-004**: The API MUST offer the same three things.
- **FR-005**: An answer MUST only be used for the picture it was given for.
- **FR-006**: The bot MUST stop waiting after its waiting room timeout, across all pictures together.
- **FR-007**: The picture MUST NOT be kept once the bot stops waiting.
- **FR-008**: Other platforms and the SDK way of joining Webex MUST NOT change.

## Success Criteria

- **SC-001**: A bot joins a personal room with a CAPTCHA after one person typed it once.
- **SC-002**: The picture is on the bot's page within 5 seconds after Webex shows it.
- **SC-003**: A bot that nobody answers for ends with "blocked by captcha" and not with a missing form.

## Assumptions

- A picture stays valid for some minutes. Webex doesn't say how long. After that, a right answer counts as a wrong one and
  the next picture appears.
- Whoever sends the bot is at their computer. Notifying someone who isn't is not part of this.
- Webex's audio CAPTCHA is not offered.
- Meeting Plus shows the CAPTCHA in a change of its own.

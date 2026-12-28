# Implementation Plan: Join Webex through the browser

**Branch**: `claude/project-thread-wb87xm` | **Date**: 2026-12-25 | **Spec**: [spec.md](spec.md)

## Summary
Add a second Webex adapter that opens the meeting link in Chrome, joins through Webex's own web client, and reports on the
meeting from inside that page. `webex_settings.join_method` picks between it and the SDK adapter.

## Technical Context
**Dependencies**: none new. **Storage**: `Bot.settings` JSON, no migration. **Testing**: Django tests for the join steps,
the setting and the adapter choice; live runs in a real meeting for everything Webex decides.

## Research (live meeting on our organization's site, 2026-12-25)
- **Joining**: landing page (`#broadcom-center-right`, "Join from this browser"), then a frame from `web.webex.com` that
  reloads once. No sign-in, CAPTCHA or lobby in the test meeting. The frame ignores the webdriver's mouse and its keys, so
  the payload clicks and types from inside.
- **Devices** turn themselves on a while after the page loads, so they are checked in the same step that clicks join.
- **The web client leaves its SDK object in `window.webex`**, with the meeting in it before the bot has joined. It fires the
  same events as the SDK we already use: members, active speaker, remote audio, destroy. So the new payload reuses the
  functions of `webex_chromedriver_page.js` instead of reading participants and speakers from the page.
- **Audio**: 3 slots of 48 kHz mono. As with the SDK, Webex doesn't say who is in which slot, so the existing
  attribution by active speaker is reused. Webex can move a speaker to another of the three in the middle of a meeting
  and leave the old slot silent (seen in a six person meeting on 2026-12-28).
- **Chat**: public and private messages arrive as `event:conversation.inmeetingchat.activity`, already decrypted. Private
  ones have the tag `DIRECT`. The sender is a person id, not a member id. Sending goes through the chat panel.
- **Captions**: "Closed captions are unavailable" for the guest. A transcription provider is needed.
- **Leaving**: clicking the leave menu had no effect; `meeting.leave()` takes effect in under a second.

- **Whole bots (two runs, 4.5 and 7 minutes)**: 70 to 74 seconds from creation to joining. Recording, transcript, chat in
  both directions and leaving worked. The first recording was covered by Chrome's dialog for the desktop app and by the
  cookie banner, so a Chrome policy blocks `webex:` links and the payload rejects cookies.
- **Notifications**: Webex shows new messages, private ones included, in a corner of the meeting. The payload makes that
  layer invisible. Checked on the page before joining, not yet with a real message.
- **Not tried yet**: a lobby, several people talking, a shared screen.

## Decisions
- **Not used: upstream PR 1232**, which gets a guest token with the client id and secret of Cisco's web client. That is
  acting as Cisco's application, and Cisco can end it at any time (FR-002).
- **Not used: reading everything from the page.** Labels and markup change more often than SDK events, and depend on the
  language. Only joining, the devices and sending chat messages use the page.
- **A subclass of `WebexBotAdapter`**: the wait for admission, failure reasons, allowlist and bot output are the same.
- **The default depends on the Service App**, and is stored when the bot is created, so authorizing a Service App later
  doesn't change scheduled bots.

## Constitution Check
| Principle | Status |
|-----------|--------|
| I. Public API compatibility | PASS. One new optional field. A request that failed before (no Service App) now works. |
| II. Platform isolation | PASS. Everything is in `bots/webex_bot_adapter/`. The SDK page only has one function split in two. |
| III. Tests for risky logic | PASS. Join steps, refusals, setting and adapter choice are tested. |
| IV. Data and secrets safety | PASS. No migration and no credentials. |
| V. Simplicity first | PASS. Reuses the SDK page's functions and the existing join loop. |
| VI. Conventional history | PASS. `feat(webex): ...`, 1.120.0. |

## Files
`bots/webex_bot_adapter/{webex_web_client_bot_adapter.py,webex_web_client_ui_methods.py,webex_web_client_payload.js}` (new),
`bots/webex_bot_adapter/webex_chromedriver_page.js`, `bots/{models,serializers,bots_api_utils}.py`,
`bots/bot_controller/bot_controller.py`, `docs/webex.md`, `docs/openapi.yml`, `version.json`, tests.

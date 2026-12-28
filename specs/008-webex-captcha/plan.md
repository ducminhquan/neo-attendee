# Implementation Plan: Let a person answer Webex's CAPTCHA

**Branch**: `claude/project-thread-k2h7uw` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary
The adapter takes a picture of the CAPTCHA and reports it. The bot controller keeps it in Redis, where the web app reads it
for the bot's page and the API. The answer goes back over the bot's existing Redis channel, and the adapter types it.

## Technical Context
**Dependencies**: none new. **Storage**: one expiring Redis key per waiting bot, no migration. **Testing**: Django tests for
the join steps, the controller, the API and the page; the real Webex page for everything but a right answer.

## Research (a personal room on our organization's site, 2026-12-28)
- Webex answers the web client's `preJoin` request with 423 and code 423013, "Force show captcha". The page then shows a form
  with a picture (120 pixels wide, 6 characters) instead of the name.
- **There is no meeting in `window.webex` at this point**, so `meeting.requiredCaptcha`, which spec 005 looked at, is never
  set. The form has to be recognized by its picture, whose address contains `/captchaservice/`.
- The page replaces the first picture by itself within about a second.
- A wrong answer brings a new picture and an error in the field within two seconds. So does the refresh button, without the
  error.
- The page can't read the pixels itself (another origin). A screenshot of the element can.
- The same form asks for a password when the meeting needs one, in a second field.
- **Not tried**: a right answer, because only a person may give one, and how long a picture stays valid.

## Decisions
- **Redis, not the database**: the picture is worthless after minutes, and the key removes itself (FR-007). A new bot state
  would change what API clients see (Principle I). The bot stays "joining".
- **The bot's page polls** every 2 seconds, only while the bot can meet a CAPTCHA. The server answers "nothing new" while the
  same picture is shown, which leaves the field alone.
- **The waiting room timeout** is reused: both are a wait for a person, and nobody has to learn another setting.
- **No webhook**: an application that has just sent a bot can poll. Add one when an application needs it.

## Constitution Check
| Principle | Status |
|-----------|--------|
| I. Public API compatibility | PASS. One new endpoint, in `docs/openapi.yml`. |
| II. Platform isolation | PASS. Recognizing and typing is in `bots/webex_bot_adapter/`. The rest does nothing unless an adapter reports a CAPTCHA. |
| III. Tests for risky logic | PASS. |
| IV. Data and secrets safety | PASS. No migration. Pictures expire. Answers aren't logged. |
| V. Simplicity first | PASS. Uses the bot's Redis channel and htmx, which the page already loads. |
| VI. Conventional history | PASS. `feat(webex): ...`, 1.122.0. |

## Files
`bots/captcha.py` (new), `bots/webex_bot_adapter/{webex_web_client_payload.js,webex_web_client_ui_methods.py}`,
`bots/{bot_adapter,bots_api_utils,bots_api_views,bots_api_urls,models,projects_views,projects_urls}.py`,
`bots/bot_controller/bot_controller.py`, `bots/templates/projects/{project_bot_detail,partials/bot_captcha}.html`,
`docs/webex.md`, `docs/openapi.yml`, `version.json`, tests.

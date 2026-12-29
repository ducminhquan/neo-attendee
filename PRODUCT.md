# Product

<!-- impeccable:product-schema 1 -->

Written from the repository's specs and docs. Lines marked _(inferred)_ are working assumptions nobody has confirmed yet;
change them if they are wrong.

## Platform

web

## Users

- People who run meeting bots: they schedule a bot, check whether it got into the meeting, answer a captcha or find out
  why it failed, and read the transcript. They also use Meeting Plus Server, one product after the other. _(inferred:
  this is the primary audience)_
- Administrators who set up credentials, bot logins, API keys, webhooks and team members. _(inferred: secondary)_
- Programs, first of all Meeting Plus Server, use the REST API and never see these pages.

## Product Purpose

Neo Attendee is a fork of Attendee. It sends bots into Zoom, Google Meet, Microsoft Teams and Webex meetings, records
and transcribes them, and hands the result to other software through a REST API and webhooks. The web pages are where
people operate and check those bots.

## Positioning

One API and one operating screen for bots on every meeting platform, self-hosted as a single Docker image with only
Postgres and Redis beside it, and speech-to-text that can point at any OpenAI-compatible server.

## Operating Context

- Often opened while a meeting is running, to see if the bot is in; the bot list and the bot page matter most.
- Mostly on a desktop, sometimes on a phone to check one bot (spec 004, story 3).
- Sign-in can be shared with Meeting Plus Server through Keycloak (spec 003).

## Capabilities and Constraints

- Django templates with Bootstrap 5.3 as the base layer. The fork keeps merging upstream, so restyle through tokens and
  Bootstrap variables, not by rewriting upstream markup.
- URLs, permissions, forms and the public API do not change for a visual reason.
- Styles, fonts, icons and scripts are served by the app: no CDN. Pages must also work with `ENABLE_CSP=true`.
- Interface text is English. Light theme only.
- Undecided: whether the interface will get a Vietnamese version.

## Brand Commitments

- Displayed name: "Neo Attendee".
- The existing look is a commitment, shared with Meeting Plus Server. `design-system/neo-attendee/MASTER.md` holds its
  rules and `static/css/app.css` its values. Refine inside that system; do not roll a new visual world.

## Evidence on Hand

- Specs in `specs/`, API reference in `docs/openapi.yml`.
- No testimonials, customer names, usage figures or benchmarks. Do not invent them.

## Product Principles

1. The state of a bot is clear at a glance, in words and not only in colour.
2. When something fails, the page says why and what to do next.
3. Someone coming from Meeting Plus Server finds nothing to relearn.
4. Dense but readable: this is a working tool, not a marketing page.

## Accessibility & Inclusion

Text contrast 4.5:1, visible focus, a label on every field and icon-only button, keyboard access to every bot, no
page-level sideways scrolling at 375, 768, 1024 and 1440 px, no motion under `prefers-reduced-motion`.

# Feature Specification: Dashboard redesign in the Meeting Plus look

**Feature Branch**: `004-ui-redesign`
**Created**: 2026-12-25
**Status**: Implemented
**Input**: Quân (2026-12-25, voice call): use the design skill (ui-ux-pro-max) to redesign the Neo Attendee web pages
so they look like Meeting Plus Server.

## Context

Meeting Plus Server and Neo Attendee are used by the same people, one after the other. Meeting Plus was redesigned with
the ui-ux-pro-max skill (its spec 002); Neo Attendee still has the stock Bootstrap look, has no phone layout and loads
its styles, icons and scripts from public CDNs. This feature gives it the same design system
(`design-system/neo-attendee/MASTER.md`). Sign-in logic (Keycloak) is spec 003 and is not part of this one.

## User Scenarios & Testing

### User Story 1 - Same look in both products (P1)
Someone moving from Meeting Plus to Neo Attendee sees the same sidebar, colours, type, buttons, tables and status labels.

**Independent Test**: open the bot list next to a Meeting Plus workspace; compare sidebar, heading, table and labels.

**Acceptance Scenarios**:
1. **Given** any signed-in page, **When** it loads, **Then** the sidebar marks the current page and all pages are one
   click away, with no collapsed submenus.
2. **Given** the sign-in, sign-up and password pages, **When** they load, **Then** they use the same card, fields and
   buttons, and every field has a visible label.

### User Story 2 - Find and read a bot (P1)
An operator scans the bot list by name and status, opens a bot, and reads its transcript next to its facts.

**Acceptance Scenarios**:
1. **Given** the bot list, **When** the operator uses only the keyboard, **Then** each bot can be reached and opened.
2. **Given** a bot page, **Then** the bot's name is the title and status, meeting link, times and ID are in a side panel.

### User Story 3 - Check a bot from a phone (P2)
**Acceptance Scenarios**:
1. **Given** a 375 px wide screen, **When** any page loads, **Then** the page itself does not scroll sideways; the
   sidebar becomes a menu opened by a button and closes after a choice.
2. **Given** the bot list on a phone, **Then** each bot is shown as a block with labelled values.

### Edge Cases
- Very long meeting links, bot names and project names wrap or are cut inside their own cell.
- No internet access from the browser: pages keep styles, icons and behaviour.
- `ENABLE_CSP=true`: no blocked styles, fonts, icons or scripts.
- Reduced-motion preference: no animation.

## Requirements

- **FR-001**: Signed-in pages MUST share one shell: sidebar (project selector, pages, settings, account, user, log out)
  and main content; below 992 px the sidebar MUST be an off-canvas menu.
- **FR-002**: Colours, type, spacing and radius MUST come from the tokens in `static/css/app.css`, with the same values
  as Meeting Plus Server.
- **FR-003**: Styles, fonts, icons and scripts MUST be served by the app itself.
- **FR-004**: Text MUST reach 4.5:1 contrast, focus MUST be visible, and every field and icon-only button MUST have a name.
- **FR-005**: Every icon used in a template MUST exist in `static/css/icons.css` (tested).
- **FR-006**: Pages MUST work at 375, 768, 1024 and 1440 px without page-level horizontal scrolling.
- **FR-007**: URLs, permissions, forms, API and sign-in logic MUST NOT change. Interface text stays in English.

## Success Criteria

- **SC-001**: The browser audit (contrast, overflow, field names, external requests) reports nothing on every page at
  the four widths, apart from text nobody sees (the video fallback, the hidden key fields).
- **SC-002**: The existing dashboard and account tests pass unchanged.

## Assumptions

- Light theme only, as in Meeting Plus.
- Bootstrap stays as the base layer: the fork keeps merging upstream templates, and re-skinning through its variables
  restyles pages that upstream adds later.

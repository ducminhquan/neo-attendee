# Implementation Plan: Sign in to NEO Attendee with the shared Keycloak

**Branch**: `claude/project-thread-7b0uy9` | **Date**: 2026-12-25 | **Spec**: [spec.md](spec.md)

## Summary
Turn on the OpenID Connect provider that ships with django-allauth (already installed, already used for Google) and
configure it from the environment. The account adapter gets three small hooks: link on first sign-in, cap the session,
and send logout through Keycloak.

## Technical Context
**Dependencies**: django-allauth 65.1.0, no new package. **Storage**: allauth's `SocialAccount` (existing table), no
migration. **Testing**: Django tests with Keycloak's HTTP answers mocked, plus a manual run against Keycloak 26.

## Research
- **Why not `mozilla-django-oidc` like Meeting Plus Server?** It would be a second login framework next to allauth.
- **Internal address**: allauth reads every endpoint from the discovery document. Keycloak with
  `KC_HOSTNAME_BACKCHANNEL_DYNAMIC=true` returns public browser addresses and internal token/userinfo addresses when
  the document is read through the internal address, so reading it from `KEYCLOAK_INTERNAL_URL` is enough.
- **Linking**: allauth finds an account by verified email but does not store the link unless
  `SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT` is on, which would also change Google. It also asks invited people
  to confirm by email what Keycloak has already verified. `pre_login` handles both, for Keycloak only. It runs after
  allauth has wiped the password of an account whose email was never confirmed, so marking the email verified there
  cannot revive an attacker's password.
- **Logout**: allauth 65.1 drops the ID token, so Keycloak shows its "Do you want to log out?" page before returning.
  Accepted: avoiding it needs a custom provider class.
- **CSP**: `form-action` also applies to the redirect after a form POST, so with `ENABLE_CSP` the Keycloak origin must
  be listed.

## Constitution Check
| Principle | Status |
|-----------|--------|
| I. Public API compatibility | PASS. No API change; a test covers API key access with Keycloak on. |
| II. Platform isolation | PASS. No bot code. |
| III. Tests for risky logic | PASS. Linking, takeover cases, logout and session limit are tested. |
| IV. Data and secrets safety | PASS. No migration. Client secret read from the environment; tokens are not stored. |
| V. Simplicity first | PASS. Reuses allauth. |
| VI. Conventional history | PASS. `feat(accounts): ...`, 1.118.0. |

## Files
`attendee/settings/base.py`, `attendee/settings/development.py`, `accounts/adapters.py`,
`accounts/templates/account/{login,signup,signup_closed}.html`, `.../partials/_keycloak_signin_button.html`,
`accounts/tests.py`, `docs/keycloak.md`, `docs/environment-variables.md`, `version.json`.

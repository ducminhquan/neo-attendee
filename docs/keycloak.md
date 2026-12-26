# Sign in with Keycloak

People can sign in to NEO Attendee with a Keycloak account. Point it at the realm your other products use (for example
Meeting Plus Server) and one Keycloak session covers all of them. Password and Google sign-in, invitations and API keys
work as before.

## 1. Add a client to the realm

Create a client next to the existing ones, in the same realm:

| Setting | Value |
|---------|-------|
| Client ID | `neo-attendee` |
| Client authentication | On (confidential) |
| Authentication flow | Standard flow only |
| Valid redirect URIs | `https://<attendee host>/accounts/oidc/keycloak/login/callback/` |
| Valid post logout redirect URIs | `https://<attendee host>/accounts/login/` |
| PKCE method | `S256` |

## 2. Configure NEO Attendee

```bash
KEYCLOAK_ISSUER=https://<keycloak host>/realms/<realm>
KEYCLOAK_CLIENT_SECRET=<secret of the client>
```

If the server can't reach Keycloak at its public address, also set `KEYCLOAK_INTERNAL_URL`, for example
`http://keycloak:8080/realms/<realm>`, and start Keycloak with `KC_HOSTNAME=https://<keycloak host>` and
`KC_HOSTNAME_BACKCHANNEL_DYNAMIC=true`.

Restart the app. The sign-in page shows "Sign in with Keycloak".

If the app runs with the development settings behind an HTTPS proxy, set `TRUST_X_FORWARDED_PROTO=true` too. Otherwise
the callback address starts with `http://` and Keycloak rejects it.

## Who gets which account

- The first time, a person whose **verified** Keycloak email matches an Attendee account gets that account. After that
  the link is the Keycloak user id, so a changed email doesn't matter.
- Anyone else gets a new account with an organization of their own. To share an organization, invite the person from the
  Team page before their first sign-in. They don't need to open the invitation email.
- With `DISABLE_SIGNUP=true`, only invited people get in.
- If Keycloak doesn't mark emails as verified, people must confirm by email, and existing accounts are not matched. For
  users that come from a directory or another identity provider, turn on "Trust Email" there.

## Sessions

Logging out also ends the Keycloak session; Keycloak asks for confirmation first. A Keycloak sign-in lasts 12 hours in
Attendee, so somebody disabled in Keycloak loses access within that time. To cut access at once, deactivate the person on
the Team page as well.

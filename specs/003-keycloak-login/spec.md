# Feature Specification: Sign in to NEO Attendee with the shared Keycloak

**Feature Branch**: `003-keycloak-login`
**Created**: 2026-12-25
**Status**: Implemented
**Input**: Quân (2026-12-25, voice call): sign in to Attendee with Keycloak, sharing the one Keycloak that Meeting
Plus Server already uses.

## User Scenarios & Testing

### User Story 1 - One account for both products (P1)
A person who has an account in the company Keycloak opens NEO Attendee, presses "Sign in with Keycloak" and lands on
the dashboard. If they are already signed in to Meeting Plus Server in the same browser, no password is asked.

**Independent Test**: with a Keycloak realm that has both clients, sign in to one product and open the other.

**Acceptance Scenarios**:
1. **Given** Keycloak is configured, **When** a person signs in for the first time, **Then** an Attendee account is
   created with their name and email, in its own organization, exactly like a Google sign-in today.
2. **Given** an Attendee account (password or invited) with the same email, and Keycloak says the email is verified,
   **When** the person signs in with Keycloak, **Then** they get that existing account with its organization, role and
   projects, without a confirmation email.
3. **Given** a linked account, **When** the email later changes in Keycloak, **Then** the person still gets the same
   Attendee account (the link is the Keycloak user id, not the email).
4. **Given** Keycloak is not configured, **Then** the sign-in pages and all behaviour are unchanged.

### User Story 2 - API clients keep working (P1)
Meeting Plus Server calls the REST API with `Authorization: Token <API key>`. Nothing about that changes.

**Acceptance Scenarios**:
1. **Given** Keycloak is configured, **When** a client calls the API with a valid key, **Then** it gets the same
   answer as before; a missing or wrong key still gets 401.

### User Story 3 - Leaving is really leaving (P2)
**Acceptance Scenarios**:
1. **Given** a Keycloak sign-in, **When** the person presses Logout, **Then** the Attendee session ends and the browser
   goes to Keycloak's logout page, which returns to the Attendee sign-in page. Meeting Plus Server behaves the same way.
2. **Given** a password or Google sign-in, **When** the person presses Logout, **Then** Keycloak is not involved.
3. **Given** a person disabled in Keycloak, **Then** their Attendee session ends at most 12 hours after they signed in,
   and they cannot sign in again.

### Edge Cases
- Keycloak does not mark the email as verified and an Attendee account with that email exists: the account is **not**
  opened (anyone who can type an email into their Keycloak profile could otherwise take it over).
- `DISABLE_SIGNUP` is on: invited people can sign in with Keycloak; anyone else sees a page telling them to ask an
  administrator for an invitation.
- An Attendee account deactivated by its administrator stays blocked, whatever Keycloak says.
- Somebody registered an account with another person's email and never confirmed it: when the real owner signs in with
  Keycloak, that old password stops working.

## Requirements
- **FR-001**: Keycloak sign-in is configured with environment variables only and is off when they are absent.
- **FR-002**: Authorization Code flow with PKCE, confidential client.
- **FR-003**: Accounts are linked by Keycloak user id (`sub`); the first link may be made through a verified email.
- **FR-004**: The server may reach Keycloak at a different address from the browser.
- **FR-005**: Logging out of a Keycloak session also ends the Keycloak session.
- **FR-006**: A Keycloak session in Attendee lasts at most 12 hours.
- **FR-007**: Password and Google sign-in, invitations and API keys are unchanged.
- **FR-008**: A development instance behind an HTTPS proxy can build `https://` callback addresses.

## Success Criteria
- **SC-001**: With one Keycloak realm, a person signed in to one product enters the other without typing a password.
- **SC-002**: Existing sign-in and API tests pass unchanged.

## Assumptions
- Each product has its own client in the same realm (`meeting-plus-web`, `neo-attendee`). Sharing one client id would
  force both products to share one secret and one list of redirect addresses.
- Organizations and roles stay in Attendee: a teammate joins an organization through the existing invitation.
- Password sign-in stays as a fallback for when Keycloak is unreachable.

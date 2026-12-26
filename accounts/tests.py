import uuid
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.conf import settings
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Organization, User
from bots.models import ApiKey, Project

ISSUER = "https://sso.example.com/realms/frt"
INTERNAL_URL = "http://keycloak:8080/realms/frt"


class FakeKeycloak:
    """Answers the requests that the server sends to Keycloak."""

    def __init__(self):
        self.claims = {"sub": "kc-1", "email": "an@example.com", "email_verified": True, "given_name": "An", "family_name": "Tran"}
        self.token_request = None

    def _response(self, data):
        return MagicMock(status_code=200, headers={"content-type": "application/json"}, json=lambda: data)

    def get(self, url, **kwargs):
        if url == f"{INTERNAL_URL}/.well-known/openid-configuration":
            return self._response(
                {
                    "authorization_endpoint": f"{ISSUER}/protocol/openid-connect/auth",
                    "token_endpoint": f"{INTERNAL_URL}/protocol/openid-connect/token",
                    "userinfo_endpoint": f"{INTERNAL_URL}/protocol/openid-connect/userinfo",
                    "token_endpoint_auth_methods_supported": ["client_secret_basic"],
                }
            )
        assert url == f"{INTERNAL_URL}/protocol/openid-connect/userinfo", url
        return self._response(self.claims)

    def request(self, method, url, data=None, **kwargs):
        assert url == f"{INTERNAL_URL}/protocol/openid-connect/token", url
        self.token_request = data
        return self._response({"access_token": "token", "token_type": "Bearer", "expires_in": 300})


@override_settings(
    KEYCLOAK_ISSUER=ISSUER,
    KEYCLOAK_CLIENT_ID="neo-attendee",
    SOCIALACCOUNT_PROVIDERS={
        "openid_connect": {
            "OAUTH_PKCE_ENABLED": True,
            "APPS": [{"provider_id": "keycloak", "name": "Keycloak", "client_id": "neo-attendee", "secret": "s", "settings": {"server_url": INTERNAL_URL}}],
        }
    },
)
class KeycloakLoginTest(TestCase):
    def setUp(self):
        self.keycloak = FakeKeycloak()
        patcher = patch("allauth.socialaccount.adapter.DefaultSocialAccountAdapter.get_requests_session", return_value=self.keycloak)
        patcher.start()
        self.addCleanup(patcher.stop)

    def sign_in(self):
        response = self.client.post(reverse("openid_connect_login", args=["keycloak"]))
        self.assertEqual(response.status_code, 302)
        self.authorize_url = urlparse(response["Location"])
        state = parse_qs(self.authorize_url.query)["state"][0]
        return self.client.get(reverse("openid_connect_callback", args=["keycloak"]), {"state": state, "code": "c"})

    def signed_in_user(self):
        pk = self.client.session.get("_auth_user_id")
        return User.objects.get(pk=pk) if pk else None

    def create_user(self, email="an@example.com", verified=True, password="old-password", **kwargs):
        user = User.objects.create_user(username=str(uuid.uuid4()), email=email, password=password, **kwargs)
        if verified is not None:
            EmailAddress.objects.create(user=user, email=email, verified=verified, primary=True)
        return user

    def test_first_sign_in_creates_an_account(self):
        response = self.sign_in()

        self.assertRedirects(response, "/", fetch_redirect_response=False)
        user = self.signed_in_user()
        self.assertEqual((user.email, user.first_name, user.last_name), ("an@example.com", "An", "Tran"))
        self.assertEqual(user.organization.projects.count(), 1)
        self.assertEqual(len(mail.outbox), 0)
        # The browser goes to the public address; the code exchange uses PKCE.
        self.assertTrue(self.authorize_url.geturl().startswith(f"{ISSUER}/protocol/openid-connect/auth?"))
        self.assertEqual(parse_qs(self.authorize_url.query)["code_challenge_method"], ["S256"])
        self.assertTrue(self.keycloak.token_request["code_verifier"])

    def test_links_existing_account_and_keeps_it_when_the_email_changes(self):
        user = self.create_user()
        self.sign_in()
        self.assertEqual(self.signed_in_user(), user)
        self.assertTrue(user.__class__.objects.get(pk=user.pk).check_password("old-password"))
        self.client.logout()

        self.keycloak.claims["email"] = "an.tran@example.com"
        self.sign_in()

        self.assertEqual(self.signed_in_user(), user)
        self.assertEqual(User.objects.count(), 1)

    def test_invited_user_joins_without_a_confirmation_email(self):
        admin = self.create_user(email="admin@example.com")
        # verified=None: accounts made by createsuperuser have no EmailAddress row at all
        for email, verified in [("invited@example.com", False), ("no-row@example.com", None)]:
            with self.subTest(email=email):
                invited = self.create_user(email=email, verified=verified, organization=admin.organization, invited_by=admin)
                self.keycloak.claims.update(sub=email, email=email)

                self.sign_in()

                self.assertEqual(self.signed_in_user(), invited)
                self.assertEqual(self.signed_in_user().organization, admin.organization)
                self.assertEqual(len(mail.outbox), 0)
                self.client.logout()

    def test_unverified_email_does_not_open_an_existing_account(self):
        user = self.create_user()
        self.keycloak.claims["email_verified"] = False

        self.sign_in()

        self.assertIsNone(self.signed_in_user())
        self.assertFalse(SocialAccount.objects.filter(user=user).exists())

    def test_squatter_loses_access_when_the_owner_signs_in(self):
        # Someone registered this email, with a password and their own Keycloak account, but never confirmed it.
        user = self.create_user(verified=False)
        SocialAccount.objects.create(user=user, provider="keycloak", uid="squatter")

        self.sign_in()

        self.assertEqual(self.signed_in_user(), user)
        user.refresh_from_db()
        self.assertFalse(user.has_usable_password())
        self.assertEqual(list(user.socialaccount_set.values_list("uid", flat=True)), ["kc-1"])

    def test_deactivated_account_stays_blocked(self):
        self.create_user(is_active=False)
        response = self.sign_in()
        self.assertRedirects(response, reverse("account_inactive"))
        self.assertIsNone(self.signed_in_user())

    @override_settings(ACCOUNT_ADAPTER="accounts.adapters.NoNewUsersAccountAdapter")
    def test_disabled_signup_only_lets_known_people_in(self):
        response = self.sign_in()
        self.assertContains(response, "Ask an administrator to invite you")
        self.assertEqual(User.objects.count(), 0)

        user = self.create_user(verified=False)
        self.sign_in()
        self.assertEqual(self.signed_in_user(), user)

    def test_session_is_capped_and_logout_goes_through_keycloak(self):
        self.sign_in()
        self.assertEqual(self.client.session.get_expiry_age(), settings.KEYCLOAK_SESSION_SECONDS)

        response = self.client.post(reverse("account_logout"))

        self.assertIsNone(self.signed_in_user())
        url = urlparse(response["Location"])
        self.assertEqual(f"{url.scheme}://{url.netloc}{url.path}", f"{ISSUER}/protocol/openid-connect/logout")
        self.assertEqual(parse_qs(url.query), {"client_id": ["neo-attendee"], "post_logout_redirect_uri": ["http://testserver/accounts/login/"]})

    def test_password_sign_in_and_logout_do_not_involve_keycloak(self):
        user = self.create_user()
        self.client.post(reverse("account_login"), {"login": user.email, "password": "old-password"})
        self.assertEqual(self.signed_in_user(), user)
        self.assertGreater(self.client.session.get_expiry_age(), settings.KEYCLOAK_SESSION_SECONDS)

        response = self.client.post(reverse("account_logout"))
        self.assertRedirects(response, "/", fetch_redirect_response=False)

    def test_api_keys_keep_working(self):
        project = Project.objects.create(name="p", organization=Organization.objects.create(name="o"))
        _, key = ApiKey.create(project=project, name="meeting-plus")

        self.assertEqual(self.client.get("/api/v1/bots", headers={"Authorization": f"Token {key}"}).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/bots", headers={"Authorization": "Token wrong"}).status_code, 401)

    def test_button_only_shows_when_configured(self):
        for page in ("account_login", "account_signup"):
            self.assertContains(self.client.get(reverse(page)), "Sign in with Keycloak")
            with override_settings(SOCIALACCOUNT_PROVIDERS={}):
                self.assertNotContains(self.client.get(reverse(page)), "Keycloak")

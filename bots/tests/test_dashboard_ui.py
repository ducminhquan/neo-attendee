import re
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from accounts.models import Organization, User, UserRole
from bots.models import Project, ProjectAccess

BASE_DIR = Path(settings.BASE_DIR)


class IconsTest(SimpleTestCase):
    def test_every_icon_used_has_a_rule(self):
        sources = [*BASE_DIR.glob("templates/**/*.html"), *BASE_DIR.glob("accounts/templates/**/*.html"), *BASE_DIR.glob("bots/templates/**/*.html"), BASE_DIR / "bots/instance_health_utils.py"]
        used = {name for path in sources for name in re.findall(r"\bbi-[a-z0-9-]+", path.read_text())}
        defined = set(re.findall(r"\.(bi-[a-z0-9-]+) \{", (BASE_DIR / "static/css/icons.css").read_text()))
        self.assertTrue(used)
        self.assertEqual(used - defined, set())


class PagesTest(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Org")
        self.project = Project.objects.create(name="Pharmacy", organization=self.organization)
        self.admin = User.objects.create_user(username="admin", email="admin@example.com", password="x", role=UserRole.ADMIN, organization=self.organization)
        self.regular = User.objects.create_user(username="regular", email="regular@example.com", password="x", role=UserRole.REGULAR_USER, organization=self.organization)
        ProjectAccess.objects.create(project=self.project, user=self.regular)

    def assert_assets_are_local(self, response):
        html = response.content.decode()
        assets = re.findall(r'<(?:script|link)\b[^>]*?\b(?:src|href)="([^"]+)"', html)
        self.assertTrue(assets)
        for asset in assets:
            self.assertTrue(asset.startswith(settings.STATIC_URL), asset)
            self.assertIsNotNone(finders.find(asset.removeprefix(settings.STATIC_URL)), asset)

    def test_sign_in_page_uses_local_assets(self):
        self.assert_assets_are_local(self.client.get(reverse("account_login")))

    def test_admin_sees_account_links(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("projects:project-bots", args=[self.project.object_id]))
        self.assert_assets_are_local(response)
        self.assertContains(response, "<title>Bots · Neo Attendee</title>", html=True)
        self.assertContains(response, reverse("projects:project-team", args=[self.project.object_id]))

    def test_regular_user_does_not_see_account_links(self):
        self.client.force_login(self.regular)
        response = self.client.get(reverse("projects:project-bots", args=[self.project.object_id]))
        self.assertContains(response, reverse("projects:project-credentials", args=[self.project.object_id]))
        self.assertNotContains(response, reverse("projects:project-team", args=[self.project.object_id]))

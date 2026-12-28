import json
from unittest.mock import MagicMock, patch

from django.test import TestCase
from django.urls import reverse

from accounts.models import Organization, User, UserRole
from bots.bot_adapter import BotAdapter
from bots.bot_controller.bot_controller import BotController
from bots.captcha_store import CaptchaStore
from bots.models import ApiKey, Bot, BotStates, Project


class BotCaptchaTestCase(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(name="Test Org", centicredits=10000)
        self.project = Project.objects.create(name="Test Project", organization=self.organization)
        self.bot = Bot.objects.create(project=self.project, name="Test Bot", meeting_url="https://acme.webex.com/meet/jane.doe", state=BotStates.JOINING)
        self.addCleanup(self.remove_captcha)

        publish_patch = patch("bots.bots_api_utils.send_sync_command")
        self.send_sync_command = publish_patch.start()
        self.addCleanup(publish_patch.stop)

    def show_captcha(self, captcha_id="captcha-1", previous_answer_was_wrong=False, seconds_left=900):
        with CaptchaStore() as captcha_store:
            captcha_store.save(self.bot.id, captcha_id=captcha_id, image_base64="cGljdHVyZQ==", previous_answer_was_wrong=previous_answer_was_wrong, seconds_left=seconds_left)

    def remove_captcha(self):
        with CaptchaStore() as captcha_store:
            captcha_store.delete(self.bot.id)

    def saved_captcha(self):
        with CaptchaStore() as captcha_store:
            return captcha_store.get(self.bot.id)


class CaptchaApiTest(BotCaptchaTestCase):
    def setUp(self):
        super().setUp()
        _, self.api_key = ApiKey.create(project=self.project, name="Test API Key")

    def get(self, api_key=None):
        return self.client.get(f"/api/v1/bots/{self.bot.object_id}/captcha", HTTP_AUTHORIZATION=f"Token {api_key or self.api_key}")

    def post(self, data, api_key=None):
        return self.client.post(f"/api/v1/bots/{self.bot.object_id}/captcha", data=json.dumps(data), content_type="application/json", HTTP_AUTHORIZATION=f"Token {api_key or self.api_key}")

    def test_returns_the_captcha(self):
        self.assertEqual(self.get().json(), {"captcha": None})

        self.show_captcha(previous_answer_was_wrong=True)
        captcha = self.get().json()["captcha"]

        self.assertEqual((captcha["id"], captcha["image_base64"], captcha["previous_answer_was_wrong"]), ("captcha-1", "cGljdHVyZQ==", True))
        self.assertIn("T", captcha["expires_at"])

    def test_a_bot_that_is_no_longer_joining_has_none(self):
        self.show_captcha()
        Bot.objects.filter(id=self.bot.id).update(state=BotStates.FATAL_ERROR)

        self.assertEqual(self.get().json(), {"captcha": None})
        self.assertEqual(self.post({"id": "captcha-1", "answer": "abc"}).status_code, 400)
        self.send_sync_command.assert_not_called()

    def test_passes_the_answer_on(self):
        self.show_captcha()

        self.assertEqual(self.post({"id": "captcha-1", "answer": " abc123 "}).status_code, 200)

        self.send_sync_command.assert_called_once_with(self.bot, "answer_captcha", captcha_id="captcha-1", answer="abc123")

    def test_asks_for_another_picture(self):
        self.show_captcha()

        self.assertEqual(self.post({"id": "captcha-1", "new_image": True}).status_code, 200)

        self.send_sync_command.assert_called_once_with(self.bot, "answer_captcha", captcha_id="captcha-1", answer="")

    def test_refuses_what_is_not_an_answer_to_the_shown_captcha(self):
        self.assertEqual(self.post({"id": "captcha-1", "answer": "abc"}).status_code, 400)

        self.show_captcha("captcha-2")
        for data in ({"id": "captcha-1", "answer": "abc"}, {"id": "captcha-2"}, {"id": "captcha-2", "answer": " "}, {"answer": "abc"}):
            with self.subTest(data=data):
                self.assertEqual(self.post(data).status_code, 400)

        self.send_sync_command.assert_not_called()

    def test_other_projects_cannot_see_or_answer_it(self):
        self.show_captcha()
        other_project = Project.objects.create(name="Other Project", organization=self.organization)
        _, other_api_key = ApiKey.create(project=other_project, name="Other API Key")

        self.assertEqual(self.get(other_api_key).status_code, 404)
        self.assertEqual(self.post({"id": "captcha-1", "answer": "abc"}, other_api_key).status_code, 404)
        self.send_sync_command.assert_not_called()


class CaptchaOnBotPageTest(BotCaptchaTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(User.objects.create_user(username="admin", email="admin@example.com", organization=self.organization, role=UserRole.ADMIN))
        self.url = reverse("projects:project-bot-captcha", args=[self.project.object_id, self.bot.object_id])

    def test_the_page_of_a_joining_webex_bot_looks_for_a_captcha(self):
        detail_url = reverse("projects:project-bot-detail", args=[self.project.object_id, self.bot.object_id])
        self.assertContains(self.client.get(detail_url), 'id="bot-captcha"')

        self.show_captcha()
        self.assertContains(self.client.get(detail_url), "data:image/png;base64,cGljdHVyZQ==")

        for changes in ({"state": BotStates.JOINED_RECORDING}, {"state": BotStates.JOINING, "meeting_url": "https://meet.google.com/abc-defg-hij"}):
            Bot.objects.filter(id=self.bot.id).update(**changes)
            self.assertNotContains(self.client.get(detail_url), 'id="bot-captcha"')

    def test_polling_only_swaps_the_part_when_the_picture_changes(self):
        self.assertEqual(self.client.get(self.url).status_code, 204)

        self.show_captcha()
        self.assertContains(self.client.get(self.url), "data:image/png;base64,cGljdHVyZQ==")
        self.assertEqual(self.client.get(self.url, {"shown": "captcha-1"}).status_code, 204)

        self.show_captcha("captcha-2", previous_answer_was_wrong=True)
        self.assertContains(self.client.get(self.url, {"shown": "captcha-1"}), "Those characters were wrong")

        self.remove_captcha()
        self.assertContains(self.client.get(self.url, {"shown": "captcha-2"}), "The answer was sent")

    def test_the_page_reloads_once_the_bot_is_no_longer_joining(self):
        Bot.objects.filter(id=self.bot.id).update(state=BotStates.JOINED_RECORDING)

        self.assertEqual(self.client.get(self.url).headers["HX-Refresh"], "true")

    def test_passes_the_answer_on(self):
        self.show_captcha()

        self.assertContains(self.client.post(self.url, {"id": "captcha-1", "answer": "abc123"}), "The answer was sent")

        self.send_sync_command.assert_called_once_with(self.bot, "answer_captcha", captcha_id="captcha-1", answer="abc123")

    def test_an_answer_to_a_replaced_picture_shows_the_current_one(self):
        self.show_captcha("captcha-2")

        self.assertContains(self.client.post(self.url, {"id": "captcha-1", "answer": "abc123"}), 'value="captcha-2"')

        self.send_sync_command.assert_not_called()

    def test_only_people_with_access_to_the_project_can_see_and_answer_it(self):
        self.show_captcha()
        self.client.force_login(User.objects.create_user(username="other", email="other@example.com", organization=self.organization, role=UserRole.REGULAR_USER))

        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, {"id": "captcha-1", "answer": "abc123"}).status_code, 403)
        self.send_sync_command.assert_not_called()


class CaptchaInBotControllerTest(BotCaptchaTestCase):
    def setUp(self):
        super().setUp()
        self.controller = object.__new__(BotController)
        self.controller.bot_in_db = self.bot
        self.controller.adapter = MagicMock()

    def test_keeps_the_captcha_until_the_adapter_says_it_is_gone(self):
        shown = {"message": BotAdapter.Messages.CAPTCHA_SHOWN, "captcha_id": "captcha-1", "image_base64": "cGljdHVyZQ==", "previous_answer_was_wrong": False, "seconds_left": 899.5}
        self.controller.take_action_based_on_message_from_adapter(shown)

        self.assertEqual(self.saved_captcha().id, "captcha-1")
        with CaptchaStore() as captcha_store:
            self.assertLessEqual(captcha_store._redis_client.ttl(CaptchaStore._key(self.bot.id)), 899)

        self.controller.take_action_based_on_message_from_adapter({"message": BotAdapter.Messages.CAPTCHA_GONE})

        self.assertIsNone(self.saved_captcha())

    def test_survives_redis_being_down(self):
        with patch.object(CaptchaStore, "delete", side_effect=ConnectionError("Redis is down")):
            self.controller.take_action_based_on_message_from_adapter({"message": BotAdapter.Messages.CAPTCHA_GONE})

    def test_gives_the_answer_to_the_adapter(self):
        self.controller.handle_redis_message({"type": "message", "data": json.dumps({"command": "answer_captcha", "captcha_id": "captcha-1", "answer": "abc123"}).encode()})

        self.controller.adapter.answer_captcha.assert_called_once_with("captcha-1", "abc123")

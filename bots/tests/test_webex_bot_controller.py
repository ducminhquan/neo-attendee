from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import TestCase

from accounts.models import Organization
from bots.bot_controller.bot_controller import BotController
from bots.bot_controller.gstreamer_pipeline import GstreamerPipeline
from bots.bot_controller.main_thread_executor import MainThreadExecutor
from bots.bots_api_utils import BotCreationSource, create_bot, resolve_webex_settings, validate_meeting_url_and_credentials
from bots.models import Bot, Project, WebexServiceApp
from bots.serializers import CreateBotSerializer
from bots.webex_bot_adapter.webex_guest_token import WebexAuthError

WEBEX_URL = "https://acme.my.webex.com/meet/jane.doe"


class WebexBotTestCase(TestCase):
    def setUp(self):
        organization = Organization.objects.create(name="Test Organization")
        self.project = Project.objects.create(name="Test Project", organization=organization)

    def add_service_app(self, refresh_token="refresh-token"):
        webex_service_app = WebexServiceApp(project=self.project, client_id="client-id", service_app_id="service-app-id", org_id="org-id")
        credentials = {"client_secret": "client-secret"}
        if refresh_token:
            credentials["refresh_token"] = refresh_token
        webex_service_app.set_credentials(credentials)


class WebexBotCreationTest(WebexBotTestCase):
    def test_creating_a_webex_bot_requires_an_authorized_service_app(self):
        expected_error = {"error": f"An authorized Webex Service App is required to create a Webex bot. Please add and authorize it at http://localhost:8000/projects/{self.project.object_id}/credentials"}
        self.assertEqual(validate_meeting_url_and_credentials(WEBEX_URL, self.project), expected_error)

        self.add_service_app(refresh_token=None)
        self.assertEqual(validate_meeting_url_and_credentials(WEBEX_URL, self.project), expected_error)

    def test_a_webex_bot_with_an_authorized_service_app_is_valid(self):
        self.add_service_app()

        self.assertIsNone(validate_meeting_url_and_credentials(WEBEX_URL, self.project))

    def test_other_platforms_do_not_need_the_webex_service_app(self):
        self.assertIsNone(validate_meeting_url_and_credentials("https://meet.google.com/abc-defg-hij", self.project))

    def test_a_webex_bot_is_transcribed_with_the_meeting_captions_by_default(self):
        serializer = CreateBotSerializer(data={"meeting_url": WEBEX_URL, "bot_name": "Test Bot"})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["transcription_settings"], {"meeting_closed_captions": {}})
        self.assertEqual(serializer.validated_data["meeting_url"], WEBEX_URL)

    def test_a_webex_bot_asks_for_the_webex_cpu_setting(self):
        bot = Bot.objects.create(name="Test Bot", project=self.project, meeting_url=WEBEX_URL)

        with patch("bots.models.os.getenv", side_effect=lambda key, default=None: {"WEBEX_AUDIO_AND_VIDEO_BOT_CPU_REQUEST": "6"}.get(key, default)):
            self.assertEqual(bot.cpu_request(), "6")


class WebexJoinMethodTest(WebexBotTestCase):
    def create_bot(self, **data):
        return create_bot(data={"meeting_url": WEBEX_URL, "bot_name": "Test Bot", **data}, source=BotCreationSource.API, project=self.project)

    def test_without_a_service_app_the_bot_joins_through_the_browser(self):
        self.add_service_app(refresh_token=None)  # entered but never authorized

        bot, error = self.create_bot()

        self.assertIsNone(error)
        self.assertEqual(bot.settings["webex_settings"], {"join_method": "web_client"})
        self.assertTrue(bot.use_webex_web_client())

    def test_with_an_authorized_service_app_the_bot_joins_with_the_sdk(self):
        self.add_service_app()

        bot, error = self.create_bot()

        self.assertIsNone(error)
        self.assertFalse(bot.use_webex_web_client())

    def test_the_browser_can_be_chosen_although_there_is_a_service_app(self):
        self.add_service_app()

        bot, error = self.create_bot(webex_settings={"join_method": "web_client"})

        self.assertIsNone(error)
        self.assertTrue(bot.use_webex_web_client())

    def test_choosing_the_sdk_needs_an_authorized_service_app(self):
        bot, error = self.create_bot(webex_settings={"join_method": "sdk"})

        self.assertIsNone(bot)
        self.assertIn("An authorized Webex Service App is required", error["error"])

    def test_unknown_settings_are_rejected(self):
        for webex_settings in ({"join_method": "phone"}, {"join_metod": "sdk"}):
            with self.subTest(webex_settings=webex_settings):
                bot, error = self.create_bot(webex_settings=webex_settings)

                self.assertIsNone(bot)
                self.assertIn("webex_settings", error)

    def test_other_platforms_keep_empty_webex_settings(self):
        self.assertEqual(resolve_webex_settings({}, "https://meet.google.com/abc-defg-hij", self.project), {})

    def test_bots_created_before_the_setting_existed_use_the_sdk(self):
        self.assertFalse(Bot(name="Old Bot", project=self.project, meeting_url=WEBEX_URL).use_webex_web_client())


class WebexBotControllerTest(WebexBotTestCase):
    def setUp(self):
        super().setUp()
        self.bot = Bot.objects.create(name="Test Bot", project=self.project, meeting_url=WEBEX_URL)
        self.controller = object.__new__(BotController)  # the controller's constructor connects to the outside world
        self.controller.bot_in_db = self.bot
        self.controller.main_thread_executor = MainThreadExecutor()

    def test_audio_is_48khz_float_like_the_other_web_bots(self):
        self.assertEqual(self.controller.mixed_audio_sample_rate(), 48000)
        self.assertEqual(self.controller.get_per_participant_audio_sample_rate(), 48000)
        self.assertEqual(self.controller.get_audio_format(), GstreamerPipeline.AUDIO_FORMAT_FLOAT)

    def test_utterances_are_moved_back_by_the_per_participant_audio_delay(self):
        self.controller.adapter = MagicMock()
        self.controller.adapter.get_per_participant_audio_utterance_delay_ms.return_value = 2000

        self.assertEqual(self.controller.get_per_participant_audio_utterance_delay_ms(), 2000)

    def test_recording_is_done_by_the_browser_not_by_a_gstreamer_pipeline(self):
        self.controller.pipeline_configuration = SimpleNamespace(record_audio=True, record_video=True, rtmp_stream_audio=False, rtmp_stream_video=False)

        self.assertIs(self.controller.should_create_gstreamer_pipeline(), False)

    def test_the_webex_adapter_is_the_adapter_for_a_webex_meeting(self):
        self.controller.get_webex_bot_adapter = MagicMock()

        self.assertIs(self.controller.get_bot_adapter(), self.controller.get_webex_bot_adapter.return_value)

    def test_the_join_method_decides_which_adapter_is_used(self):
        for join_method, expected_adapter in (("web_client", "WebexWebClientBotAdapter"), ("sdk", "WebexBotAdapter")):
            with self.subTest(join_method=join_method), patch(f"bots.webex_bot_adapter.{expected_adapter}") as adapter_class:
                self.bot.settings = {"webex_settings": {"join_method": join_method}}
                controller = MagicMock(bot_in_db=self.bot)

                self.assertIs(BotController.get_webex_bot_adapter(controller), adapter_class.return_value)

    def test_the_guest_token_is_created_from_the_project_service_app(self):
        self.add_service_app()

        with patch("bots.webex_bot_adapter.webex_guest_token.create_guest_token_from_refresh_token", return_value="guest-token") as create_guest_token:
            guest_token = self.controller.create_webex_guest_token()

        self.assertEqual(guest_token, "guest-token")
        create_guest_token.assert_called_once_with("client-id", "client-secret", "refresh-token", subject=f"attendee-{self.bot.object_id}", display_name="Test Bot")

    def test_creating_a_guest_token_without_an_authorized_service_app_is_an_authorization_error(self):
        with self.assertRaises(WebexAuthError):
            self.controller.create_webex_guest_token()

        self.add_service_app(refresh_token=None)
        with self.assertRaises(WebexAuthError):
            self.controller.create_webex_guest_token()

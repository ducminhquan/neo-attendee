import os
import re
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings
from selenium.common.exceptions import NoSuchFrameException

from bots import webex_bot_adapter
from bots.web_bot_adapter.ui_methods import (
    UiBlockedByCaptchaException,
    UiCouldNotLocateElementException,
    UiIncorrectPasswordException,
    UiLoginRequiredException,
    UiMeetingNotFoundException,
)
from bots.webex_bot_adapter import WebexWebClientBotAdapter

MEETING_URL = "https://acme.webex.com/acme/j.php?MTID=m0123456789abcdef0123456789abcdef"
LANDING_PAGE_URL = "https://acme.webex.com/wbxmjs/joinservice/sites/acme/meeting/download/0123456789abcdef?MTID=m0123456789abcdef0123456789abcdef"


class FakeClock:
    """Makes every call to sleep advance time, so waiting for a timeout does not take any real time."""

    def __init__(self):
        self.now = 0

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class WebexWebClientTestCase(SimpleTestCase):
    def setUp(self):
        self.adapter = object.__new__(WebexWebClientBotAdapter)  # none of these tests need the adapter's constructor
        self.adapter.display_name = 'Bot "Quote"'
        self.adapter.meeting_url = MEETING_URL
        self.adapter.room_sync_source_participant_configuration = None
        self.adapter.driver = MagicMock(current_url=LANDING_PAGE_URL)
        self.adapter.driver.find_elements.return_value = [MagicMock()]

        self.clock = FakeClock()
        clock_patch = patch("bots.webex_bot_adapter.webex_web_client_ui_methods.time", self.clock)
        clock_patch.start()
        self.addCleanup(clock_patch.stop)

    def page_goes_through(self, *states):
        """The page reports these states in order, and keeps reporting the last one"""
        remaining = list(states)

        def execute_script(script, *args):
            if "webexPreJoinState" not in script:
                return None
            state = remaining.pop(0) if len(remaining) > 1 else remaining[0]
            if isinstance(state, Exception):
                raise state
            return state

        self.adapter.driver.execute_script.side_effect = execute_script


class WebexJoinFormTest(WebexWebClientTestCase):
    def test_waits_until_the_form_is_ready_and_stays_in_its_frame(self):
        self.page_goes_through("loading", NoSuchFrameException("the web client reloaded its frame"), None, "ready")

        self.adapter.wait_for_join_form()

        self.assertEqual(self.adapter.driver.switch_to.mock_calls[-1][0], "frame")

    def test_what_stops_a_guest_is_reported(self):
        for state, expected_exception in {"blocked_by_captcha": UiBlockedByCaptchaException, "incorrect_password": UiIncorrectPasswordException, "login_required": UiLoginRequiredException}.items():
            with self.subTest(state=state):
                self.page_goes_through("loading", state)

                with self.assertRaises(expected_exception):
                    self.adapter.wait_for_join_form()

    def test_a_sign_in_link_that_appears_before_the_form_does_not_stop_the_bot(self):
        self.page_goes_through("login_required", "login_required", "ready")

        self.adapter.wait_for_join_form()

    def test_a_missing_meeting_is_reported(self):
        self.adapter.driver.current_url = "https://acme.webex.com/webappng/sites/acme/meeting/info/meetingnotfound?MTID=m0&errorType=notFound"

        with self.assertRaises(UiMeetingNotFoundException):
            self.adapter.wait_for_join_form()

    def test_being_sent_to_a_sign_in_page_is_reported(self):
        for url in ("https://idbroker.webex.com/idb/oauth2/v1/authorize", "https://login.example.com/saml", "https://acme.webex.com.example.com/"):
            with self.subTest(url=url):
                self.adapter.driver.current_url = url

                with self.assertRaises(UiLoginRequiredException):
                    self.adapter.wait_for_join_form()

    def test_a_form_that_never_appears_is_retried(self):
        self.page_goes_through("loading")

        with self.assertRaises(UiCouldNotLocateElementException):
            self.adapter.wait_for_join_form()


class WebexAskToJoinTest(WebexWebClientTestCase):
    def test_asks_until_the_page_accepts_it(self):
        self.adapter.driver.execute_script.side_effect = [False, False, True]

        self.adapter.ask_to_join()

        self.adapter.driver.execute_script.assert_called_with("return window.askToJoin(arguments[0])", 'Bot "Quote"')
        self.assertEqual(self.adapter.driver.execute_script.call_count, 3)

    def test_a_page_that_never_accepts_it_is_retried(self):
        self.adapter.driver.execute_script.return_value = False

        with self.assertRaises(UiCouldNotLocateElementException):
            self.adapter.ask_to_join()


class WebexWebClientChatTest(WebexWebClientTestCase):
    def test_sends_messages_to_everyone(self):
        self.adapter.send_chat_message("Xin chào", to_user_uuid=None)

        self.adapter.driver.execute_script.assert_called_once_with("window.sendWebexChatMessage(arguments[0]);", "Xin chào")

    def test_a_private_message_is_not_shown_to_everyone(self):
        self.adapter.send_chat_message("Xin chào", to_user_uuid="participant")

        self.adapter.driver.execute_script.assert_not_called()


class WebexWebClientChromePoliciesTest(WebexWebClientTestCase):
    @override_settings(ENFORCE_DOMAIN_ALLOWLIST_IN_CHROME=False)
    def test_the_landing_page_cannot_open_the_desktop_app(self):
        self.assertEqual(self.adapter.subclass_specific_chrome_policies(), {"URLBlocklist": ["webex:*"]})

    @override_settings(ENFORCE_DOMAIN_ALLOWLIST_IN_CHROME=True)
    def test_the_domain_allowlist_is_kept(self):
        self.assertEqual(self.adapter.subclass_specific_chrome_policies()["URLBlocklist"], ["*"])


class WebexWebClientPayloadTest(WebexWebClientTestCase):
    def read_payload(self, file_name):
        with open(os.path.join(os.path.dirname(webex_bot_adapter.__file__), "..", file_name)) as payload:
            return payload.read()

    def test_the_sdk_page_is_not_told_to_join_by_itself(self):
        initial_data_code = self.adapter.subclass_specific_initial_data_code()

        self.assertIn("perParticipantAudioUtteranceDelayMs: 2000", initial_data_code)
        self.assertNotIn("meetingUrl", initial_data_code)
        self.assertNotIn("guestToken", initial_data_code)

    def test_the_sdk_page_still_has_what_the_web_client_payload_uses(self):
        *_, page, payload = self.adapter.get_chromedriver_payload_file_names()
        page_source, payload_source = self.read_payload(page), self.read_payload(payload)

        for name in ("handleMeetingDestroyed", "handleMembersUpdate", "handleActiveSpeakerChanged", "handleRemoteShareStarted", "handleRemoteShareStopped", "captureAudioSlot", "handleSelfLobbyWaiting", "handleSelfGuestAdmitted", "startCaptions", "failJoin", "send"):
            with self.subTest(name=name):
                self.assertIn(name, payload_source)
                self.assertRegex(page_source, rf"(?m)^(async )?function {name}\(")

    def test_every_function_python_calls_exists(self):
        payload_source = "".join(self.read_payload(file_name) for file_name in self.adapter.get_chromedriver_payload_file_names())

        for name in ("webexPreJoinState", "askToJoin", "sendWebexChatMessage", "leaveMeeting", "webexJoinState"):
            with self.subTest(name=name):
                self.assertTrue(re.search(rf"(?m)^window\.{name} = ", payload_source))

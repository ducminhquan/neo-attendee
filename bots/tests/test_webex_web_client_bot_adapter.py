import os
import re
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings
from selenium.common.exceptions import NoSuchFrameException

from bots import webex_bot_adapter
from bots.automatic_leave_configuration import AutomaticLeaveConfiguration
from bots.bot_adapter import BotAdapter
from bots.web_bot_adapter.ui_methods import (
    UiBlockedByCaptchaException,
    UiCouldNotLocateElementException,
    UiIncorrectPasswordException,
    UiLoginRequiredException,
    UiMeetingNotFoundException,
    UiRetryableException,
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
        self.adapter.automatic_leave_configuration = AutomaticLeaveConfiguration(waiting_room_timeout_seconds=900)
        self.adapter.left_meeting = self.adapter.cleaned_up = False
        self.adapter.send_message_callback = MagicMock()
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
        for state, expected_exception in {"incorrect_password": UiIncorrectPasswordException, "login_required": UiLoginRequiredException}.items():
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


class FakeCaptchaPage:
    """Behaves like the web client in front of a meeting with a CAPTCHA. The right answer to every picture is its id."""

    def __init__(self, captcha_ids, pictures_that_load_late=()):
        self.captcha_ids = list(captcha_ids)
        self.pictures_that_load_late = list(pictures_that_load_late)
        self.entered = []

    @property
    def captcha_id(self):
        return self.captcha_ids[0] if self.captcha_ids else None

    def execute_script(self, script, *args):
        if "webexPreJoinState" in script:
            return "captcha" if self.captcha_id else "ready"
        if "webexCaptchaId" in script:
            return self.captcha_id
        if "loadedWebexCaptchaImage" in script:
            if self.captcha_id in self.pictures_that_load_late:
                self.pictures_that_load_late.remove(self.captcha_id)
                return None
            return MagicMock(screenshot_as_base64=f"picture of {self.captcha_id}")
        if "enterWebexCaptcha" in script:
            self.entered.append(args[0])
            self.captcha_ids = [] if args[0] == self.captcha_id else self.captcha_ids[1:]
            return True
        if "replaceWebexCaptcha" in script:
            self.captcha_ids.pop(0)


class WebexCaptchaTest(WebexWebClientTestCase):
    def meet_captcha(self, page, answers):
        """Joins, with a person who gives these answers, one for each CAPTCHA they are shown. None is no answer."""
        self.shown = []
        remaining = list(answers)

        def send_message(message):
            if message["message"] != BotAdapter.Messages.CAPTCHA_SHOWN:
                return
            self.shown.append((message["captcha_id"], message["image_base64"], message["previous_answer_was_wrong"]))
            answer = remaining.pop(0)
            if answer is not None:
                self.adapter.answer_captcha(message["captcha_id"], answer)

        self.adapter.send_message_callback.side_effect = send_message
        self.adapter.driver.execute_script.side_effect = page.execute_script
        self.adapter.wait_for_join_form()

    def assert_captcha_is_gone(self):
        self.adapter.send_message_callback.assert_called_with({"message": BotAdapter.Messages.CAPTCHA_GONE})

    def test_enters_what_a_person_typed(self):
        page = FakeCaptchaPage(["a"])

        self.meet_captcha(page, ["a"])

        self.assertEqual(self.shown, [("a", "picture of a", False)])
        self.assertEqual(page.entered, ["a"])
        self.assert_captcha_is_gone()

    def test_a_wrong_answer_brings_the_next_picture(self):
        self.meet_captcha(FakeCaptchaPage(["a", "b"]), ["wrong", "b"])

        self.assertEqual(self.shown, [("a", "picture of a", False), ("b", "picture of b", True)])

    def test_another_picture_can_be_asked_for(self):
        page = FakeCaptchaPage(["a", "b"])

        self.meet_captcha(page, ["", "b"])

        self.assertEqual(self.shown, [("a", "picture of a", False), ("b", "picture of b", False)])
        self.assertEqual(page.entered, ["b"])

    def test_waits_for_the_picture_to_load(self):
        self.meet_captcha(FakeCaptchaPage(["a"], pictures_that_load_late=["a"]), ["a"])

        self.assertEqual(self.shown, [("a", "picture of a", False)])

    def test_a_picture_that_webex_replaces_meanwhile_is_not_shown(self):
        page = FakeCaptchaPage(["a", "b"])
        execute_script = page.execute_script

        def replace_after_the_picture(script, *args):
            result = execute_script(script, *args)
            if "loadedWebexCaptchaImage" in script and page.captcha_id == "a":
                page.captcha_ids.pop(0)
            return result

        page.execute_script = replace_after_the_picture
        self.meet_captcha(page, ["b"])

        self.assertEqual(self.shown, [("b", "picture of b", False)])

    def test_the_same_picture_is_shown_again_when_webex_does_not_react(self):
        page = FakeCaptchaPage(["a"])
        execute_script = page.execute_script
        page.execute_script = lambda script, *args: True if "enterWebexCaptcha" in script and len(self.shown) == 1 else execute_script(script, *args)

        self.meet_captcha(page, ["a", "a"])

        self.assertEqual([captcha_id for captcha_id, _, _ in self.shown], ["a", "a"])

    def test_only_the_first_answer_to_the_shown_picture_counts(self):
        self.adapter.shown_captcha_id = "b"

        self.adapter.answer_captcha("a", "for an older picture")
        self.adapter.answer_captcha("b", "first")
        self.adapter.answer_captcha("b", "second")

        self.assertEqual(self.adapter.captcha_response, {"answer": "first"})

    def test_gives_up_when_nobody_answers(self):
        with self.assertRaises(UiBlockedByCaptchaException):
            self.meet_captcha(FakeCaptchaPage(["a"]), [None])

        self.assertGreater(self.clock.now, 900)
        self.assert_captcha_is_gone()

    def test_wrong_answers_do_not_extend_the_wait(self):
        def answer_late(script, *args):
            if "enterWebexCaptcha" in script:
                self.clock.sleep(400)
            return page_execute_script(script, *args)

        page = FakeCaptchaPage("abcdef")
        page_execute_script, page.execute_script = page.execute_script, answer_late

        with self.assertRaises(UiBlockedByCaptchaException):
            self.meet_captcha(page, ["wrong"] * 6)

        self.assertEqual(len(page.entered), 3)

    def test_stops_waiting_when_the_bot_leaves(self):
        self.adapter.left_meeting = True

        with self.assertRaises(UiRetryableException):
            self.meet_captcha(FakeCaptchaPage(["a"]), [None])

        self.assert_captcha_is_gone()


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

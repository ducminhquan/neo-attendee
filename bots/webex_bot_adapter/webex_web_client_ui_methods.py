import logging
import time
from urllib.parse import urlparse

from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By

from bots.web_bot_adapter.ui_methods import (
    UiBlockedByCaptchaException,
    UiCouldNotLocateElementException,
    UiIncorrectPasswordException,
    UiLoginRequiredException,
    UiMeetingNotFoundException,
    UiRetryableException,
)

from .webex_ui_methods import WebexUIMethods

logger = logging.getLogger(__name__)

JOIN_FORM_STEP = "wait_for_join_form"
JOIN_FORM_TIMEOUT_SECONDS = 90
ASK_TO_JOIN_TIMEOUT_SECONDS = 30
# The sign-in link of the join form can appear before the form itself
LOGIN_REQUIRED_AFTER_SECONDS = 10
CAPTCHA_STEP = "wait_for_captcha_answer"
CAPTCHA_SUBMIT_TIMEOUT_SECONDS = 5
# How long Webex gets to react to an answer before the same picture is shown again
CAPTCHA_REACTION_TIMEOUT_SECONDS = 10

WEB_CLIENT_FRAME_SELECTOR = 'iframe[src*="//web.webex.com/"]'
# The page around the web client first offers the desktop app and "Join from this browser", and can show a cookie banner
CLICK_THROUGH_LANDING_PAGE_SCRIPT = """
document.querySelector('#broadcom-center-right')?.click();
[...document.querySelectorAll('button')].find((button) => button.textContent.trim() === 'Reject')?.click();
"""

PRE_JOIN_FAILURE_EXCEPTIONS = {
    "incorrect_password": UiIncorrectPasswordException,
}


class WebexWebClientUIMethods(WebexUIMethods):
    """Joins a meeting through Webex's own web client, as a guest who opens the meeting link in a browser does."""

    shown_captcha_id = None
    captcha_response = None

    def attempt_to_join_meeting(self):
        self.failed_to_join_reason = None

        self.driver.get(self.meeting_url)
        self.wait_for_join_form()
        self.ask_to_join()
        self.wait_to_be_admitted_to_meeting()
        self.ready_to_show_bot_image()

    # Leaves the driver in the web client's frame. Everything after this, up to leaving the meeting, happens in there.
    def wait_for_join_form(self):
        started_at = time.time()
        login_required_since = None
        captcha_deadline = None

        while time.time() - started_at < JOIN_FORM_TIMEOUT_SECONDS:
            self.driver.switch_to.default_content()
            self.raise_if_sent_away_from_meeting(self.driver.current_url)
            self.driver.execute_script(CLICK_THROUGH_LANDING_PAGE_SCRIPT)

            state = self.read_pre_join_state()
            if state == "ready":
                logger.info("The Webex join form is ready")
                return
            if state == "captcha":
                captcha_deadline = captcha_deadline or time.time() + self.automatic_leave_configuration.waiting_room_timeout_seconds
                self.have_person_answer_captcha(captcha_deadline)
                started_at = time.time()
                continue
            if state in PRE_JOIN_FAILURE_EXCEPTIONS:
                raise PRE_JOIN_FAILURE_EXCEPTIONS[state](f"Webex cannot be joined: {state}", JOIN_FORM_STEP)
            if state != "login_required":
                login_required_since = None
            elif login_required_since is None:
                login_required_since = time.time()
            elif time.time() - login_required_since > LOGIN_REQUIRED_AFTER_SECONDS:
                raise UiLoginRequiredException("Webex does not let guests join this meeting", JOIN_FORM_STEP)

            time.sleep(0.5)

        raise UiCouldNotLocateElementException("The Webex join form did not appear", JOIN_FORM_STEP)

    def raise_if_sent_away_from_meeting(self, url):
        if "/meetingnotfound" in url:
            raise UiMeetingNotFoundException("Webex could not find the meeting", JOIN_FORM_STEP)

        # Sites that need everyone to sign in redirect to Webex's identity broker or to the organization's own sign-in page
        host = urlparse(url).hostname or ""
        if host.startswith("idbroker") or not host.endswith(".webex.com"):
            raise UiLoginRequiredException(f"Webex redirected to {host} to sign in", JOIN_FORM_STEP)

    def read_pre_join_state(self):
        try:
            for frame in self.driver.find_elements(By.CSS_SELECTOR, WEB_CLIENT_FRAME_SELECTOR):
                self.driver.switch_to.frame(frame)
                return self.driver.execute_script("return window.webexPreJoinState?.()")
        except WebDriverException as e:
            # The web client reloads its frame while it starts
            logger.info(f"Could not read the state of the Webex web client: {e.__class__.__name__}")
        return "loading"

    # Returns once Webex has accepted the answer. The bot never answers by itself, it only passes on what a person typed.
    def have_person_answer_captcha(self, deadline):
        self.shown_captcha_id = None
        previous_answer_was_wrong = False
        try:
            while captcha_id := self.read_captcha_id():
                if self.left_meeting or self.cleaned_up:
                    raise UiRetryableException("The bot left while it waited for an answer to the CAPTCHA", CAPTCHA_STEP)
                if time.time() > deadline:
                    raise UiBlockedByCaptchaException("Nobody answered the Webex CAPTCHA in time", CAPTCHA_STEP)

                if captcha_id != self.shown_captcha_id:
                    self.show_captcha(captcha_id, previous_answer_was_wrong, deadline)
                elif self.captcha_response:
                    previous_answer_was_wrong = bool(self.captcha_response["answer"])
                    self.enter_captcha_response(captcha_id)
                time.sleep(0.5)
        finally:
            self.send_message_callback({"message": self.Messages.CAPTCHA_GONE})
        logger.info("The Webex CAPTCHA is gone")

    def read_captcha_id(self):
        try:
            return self.driver.execute_script("return window.webexCaptchaId?.()")
        except WebDriverException as e:
            logger.info(f"Could not read the Webex CAPTCHA: {e.__class__.__name__}")
            return None

    def show_captcha(self, captcha_id, previous_answer_was_wrong, deadline):
        try:
            # The page itself can't read the picture, because it comes from another origin
            image = self.driver.execute_script("return window.loadedWebexCaptchaImage()")
            image_base64 = image and image.screenshot_as_base64
        except WebDriverException as e:
            logger.info(f"Could not take a picture of the Webex CAPTCHA: {e.__class__.__name__}")
            return
        # Webex replaces the first picture by itself, possibly while we were taking ours
        if not image_base64 or self.read_captcha_id() != captcha_id:
            return

        logger.info("Webex shows a CAPTCHA. Waiting for a person to answer it")
        self.captcha_response = None
        self.shown_captcha_id = captcha_id
        self.send_message_callback(
            {
                "message": self.Messages.CAPTCHA_SHOWN,
                "captcha_id": captcha_id,
                "image_base64": image_base64,
                "previous_answer_was_wrong": previous_answer_was_wrong,
                "seconds_left": deadline - time.time(),
            }
        )

    # Called from the main thread, while the thread that joins the meeting waits. An empty answer asks for another picture.
    def answer_captcha(self, captcha_id, answer):
        if captcha_id == self.shown_captcha_id and self.captcha_response is None:
            self.captcha_response = {"answer": answer}

    def enter_captcha_response(self, captcha_id):
        answer = self.captcha_response["answer"]
        self.shown_captcha_id = None
        self.send_message_callback({"message": self.Messages.CAPTCHA_GONE})

        if answer:
            logger.info("Entering the answer to the Webex CAPTCHA")
            self.wait_until(lambda: self.driver.execute_script("return window.enterWebexCaptcha(arguments[0])", answer), CAPTCHA_SUBMIT_TIMEOUT_SECONDS)
        else:
            logger.info("Asking Webex for another CAPTCHA")
            self.driver.execute_script("window.replaceWebexCaptcha()")
        self.wait_until(lambda: self.read_captcha_id() != captcha_id, CAPTCHA_REACTION_TIMEOUT_SECONDS)

    def wait_until(self, condition, timeout_seconds):
        started_at = time.time()
        while not condition() and time.time() - started_at < timeout_seconds:
            time.sleep(0.5)

    def ask_to_join(self):
        started_at = time.time()
        while time.time() - started_at < ASK_TO_JOIN_TIMEOUT_SECONDS:
            if self.driver.execute_script("return window.askToJoin(arguments[0])", self.display_name):
                logger.info("Asked to join the Webex meeting")
                return
            time.sleep(0.5)
        raise UiCouldNotLocateElementException("The Webex join button could not be clicked", "ask_to_join")

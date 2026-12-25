import json
import logging

from bots.webex_bot_adapter.webex_bot_adapter import WebexBotAdapter
from bots.webex_bot_adapter.webex_web_client_ui_methods import WebexWebClientUIMethods

logger = logging.getLogger(__name__)


class WebexWebClientBotAdapter(WebexWebClientUIMethods, WebexBotAdapter):
    """Joins through Webex's own web client, with nothing but the meeting link. WebexBotAdapter needs a Service App."""

    def get_chromedriver_payload_file_names(self):
        return [
            *super().get_chromedriver_payload_file_names(),
            # Reports on the meeting. Without a meetingUrl in its initial data it doesn't join one itself.
            "webex_bot_adapter/webex_chromedriver_page.js",
            "webex_bot_adapter/webex_web_client_payload.js",
        ]

    def subclass_specific_initial_data_code(self):
        return f"window.webexInitialData = {{perParticipantAudioUtteranceDelayMs: {json.dumps(self.get_per_participant_audio_utterance_delay_ms())}}};"

    def subclass_specific_chrome_policies(self):
        # The landing page also tries to open the desktop app. Chrome would ask about that in a dialog of its own, which
        # covers the meeting in the recording. A blocklist that is already there blocks every scheme.
        return super().subclass_specific_chrome_policies() or {"URLBlocklist": ["webex:*"]}

    def send_chat_message(self, text, to_user_uuid, thread_id=None):
        if to_user_uuid:
            logger.warning("Not sending a private chat message, because the Webex bot can only write to everyone")
            return
        self.driver.execute_script("window.sendWebexChatMessage(arguments[0]);", text)

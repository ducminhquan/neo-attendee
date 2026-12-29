import os
import shutil

from django.test import SimpleTestCase
from selenium import webdriver
from selenium.webdriver.chrome.service import Service

from bots import webex_bot_adapter

# Loads both page scripts without the web client, and gives them a meeting the bot has already joined
JOIN = """
window.sent = [];
window.ws = { sendJson: (message) => window.sent.push(message) };
window.initialData = {};
window.webexInitialData = {};
const self = { id: 'bot', isInMeeting: true };
const joinedMeeting = { state: 'JOINED', on: () => {}, members: { selfId: 'bot', on: () => {}, membersCollection: { members: { bot: self } } } };
window.webex = { meetings: { getAllMeetings: () => ({ joinedMeeting }) }, internal: { mercury: { on: () => {} } } };
for (const source of arguments) {
    const script = document.createElement('script');
    script.textContent = source;
    document.head.append(script);
}
followWebClient();
"""

SHOW_CHAT_BUTTON = """
const button = document.createElement('button');
button.dataset.test = 'in-meeting-chat-toggle-button';
document.body.append(button);
"""

WAIT_AND_READ_CHAT_STATUS = """
const done = arguments[0];
setTimeout(() => done(window.sent.filter(({ type }) => type === 'ChatStatusChange').map(({ change }) => change)), 500);
"""


class WebexWebClientChatTest(SimpleTestCase):
    def setUp(self):
        options = webdriver.ChromeOptions()
        for argument in ("--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"):
            options.add_argument(argument)
        self.driver = webdriver.Chrome(options=options, service=Service(executable_path=shutil.which("chromedriver")))
        self.addCleanup(self.driver.quit)

    def read_script(self, name):
        with open(os.path.join(os.path.dirname(webex_bot_adapter.__file__), name)) as script:
            return script.read()

    def test_chat_is_only_ready_once_webex_shows_its_button(self):
        self.driver.get("about:blank")
        self.driver.execute_script(JOIN, self.read_script("webex_chromedriver_page.js"), self.read_script("webex_web_client_payload.js"))

        self.assertEqual(self.driver.execute_async_script(WAIT_AND_READ_CHAT_STATUS), [])
        self.assertEqual(self.driver.execute_script("return joinState.phase"), "joined")

        self.driver.execute_script(SHOW_CHAT_BUTTON)

        self.assertEqual(self.driver.execute_async_script(WAIT_AND_READ_CHAT_STATUS), ["ready_to_send"])

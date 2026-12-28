import json
import os
import shutil

from django.test import SimpleTestCase
from selenium import webdriver
from selenium.webdriver.chrome.service import Service

from bots import webex_bot_adapter

PAGE_SCRIPT_PATH = os.path.join(os.path.dirname(webex_bot_adapter.__file__), "webex_chromedriver_page.js")

# Loads the page script without joining a meeting, on a clock the test advances itself. The payload is wrapped in a
# script element because the test needs its top level constants.
SET_UP_PAGE = """
window.sent = [];
window.clock = 1_000_000;
Date.now = () => window.clock;
window.ws = { sendPerParticipantAudio: (memberId, samples) => window.sent.push([memberId, samples.source]) };
window.initialData = { sendPerParticipantAudio: true };
window.webexInitialData = { perParticipantAudioUtteranceDelayMs: 2000 };
const script = document.createElement('script');
script.textContent = arguments[0];
document.head.append(script);
meeting = { members: { selfId: 'bot' } };
"""

# Each slot is [memberId, memberScores] and each step is [seconds, reported speakers, who is audible in each slot]
PLAY = """
const [slots, steps] = JSON.parse(arguments[0]);
for (const [memberId, scores] of slots) {
    audioSlots.push({ queue: [], memberScores: new Map(Object.entries(scores)), memberId, lastAudibleAt: 0 });
}
for (const [seconds, reported, audible] of steps) {
    reportedSpeakerIds = new Set(reported);
    for (let frame = 0; frame < seconds * 50; frame++) {
        window.clock += 20;
        audioSlots.forEach((slot, index) => {
            const samples = new Float32Array(960).fill(audible[index] ? 0.1 : 0);
            samples.source = audible[index];
            handleSlotAudio(slot, samples);
        });
    }
}
return window.sent.filter(([, source]) => source);
"""


class WebexAudioSlotsTest(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        options = webdriver.ChromeOptions()
        for argument in ("--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"):
            options.add_argument(argument)
        cls.driver = webdriver.Chrome(options=options, service=Service(executable_path=shutil.which("chromedriver")))
        cls.addClassCleanup(cls.driver.quit)
        with open(PAGE_SCRIPT_PATH) as page_script:
            cls.page_script = page_script.read()

    def play(self, slots, steps):
        self.driver.get("about:blank")
        self.driver.execute_script(SET_UP_PAGE, self.page_script)
        return self.driver.execute_script(PLAY, json.dumps([slots, steps]))

    def test_a_speaker_webex_moved_to_another_slot_is_still_heard(self):
        # The state of a bot that had stopped transcribing in a real meeting: ana was talking in the third slot, which had
        # no member because the first one, silent since Webex moved her, never lost her
        slots = [["ana", {"ana": 0.31}], ["binh", {"ana": 0.02, "binh": 0.78}], [None, {"ana": 1.0, "binh": 0.0}]]

        sent = self.play(slots, [[10, ["ana"], [None, None, "ana"]]])

        self.assertEqual({tuple(frame) for frame in sent}, {("ana", "ana")})
        # Everything but the last two seconds, which are still held back
        self.assertGreaterEqual(len(sent), 8 * 50)

    def test_a_speaker_webex_moved_after_a_long_turn_loses_nothing(self):
        steps = [[20, ["ana"], ["ana", None, None]], [2, [], [None, None, None]], [10, ["ana"], [None, None, "ana"]], [2, [], [None, None, None]]]

        sent = self.play([[None, {}], [None, {}], [None, {}]], steps)

        self.assertEqual({tuple(frame) for frame in sent}, {("ana", "ana")})
        self.assertGreaterEqual(len(sent), 29 * 50)

    def test_people_who_take_turns_keep_their_own_slots(self):
        turns = [[5, ["ana"], ["ana", None]], [5, ["binh"], [None, "binh"]], [3, ["ana", "binh"], ["ana", "binh"]]] * 4

        sent = self.play([[None, {}], [None, {}]], turns + [[2, [], [None, None]]])

        self.assertEqual({tuple(frame) for frame in sent}, {("ana", "ana"), ("binh", "binh")})

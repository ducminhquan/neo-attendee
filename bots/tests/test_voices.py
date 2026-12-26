from unittest import mock

import numpy as np
from django.test import SimpleTestCase, TransactionTestCase
from django.utils import timezone

from accounts.models import Organization
from bots import voices
from bots.models import (
    ApiKey,
    Bot,
    Credentials,
    Participant,
    Project,
    Recording,
    RecordingManager,
    RecordingStates,
    RecordingTranscriptionStates,
    RecordingTypes,
    TranscriptionProviders,
    TranscriptionTypes,
    Utterance,
)
from bots.tasks.process_utterance_task import get_transcription_via_openai

rng = np.random.default_rng(0)


def person():
    """A voice: vectors around a random direction, about 0.9 alike, and 0.0 to another person's."""
    centre = rng.normal(size=192)
    centre /= np.linalg.norm(centre)

    def says():
        v = centre + rng.normal(size=192) * 0.35 / np.sqrt(192)
        return (v / np.linalg.norm(v)).tolist()

    return says


class TellApartTest(SimpleTestCase):
    def test_voices_are_numbered_in_the_order_they_speak(self):
        a, b, c = person(), person(), person()
        order = [b, a, b, c, a, c, b, a, c]
        heard = [(i, "A", 8.0, says()) for i, says in enumerate(order)]
        numbers = {b: 1, a: 2, c: 3}
        self.assertEqual(voices.tell_apart(heard), {(i, "A"): numbers[says] for i, says in enumerate(order)})

    def test_one_person_is_not_a_shared_microphone(self):
        a = person()
        self.assertEqual(voices.tell_apart([(i, "A", 5.0, a()) for i in range(20)]), {})

    def test_a_visitor_or_a_noise_does_not_make_a_shared_microphone(self):
        a, b = person(), person()
        talk = [(i, "A", 5.0, a()) for i in range(20)]
        self.assertEqual(voices.tell_apart(talk + [(20, "A", 30.0, b())]), {}, "said once")
        self.assertEqual(voices.tell_apart(talk + [(20, "A", 9.0, b()), (21, "A", 9.0, b())]), {}, "said little")

    def test_short_speech_goes_to_the_voice_it_sounds_most_like(self):
        a, b = person(), person()
        heard = [(i, "A", 12.0, says()) for i, says in enumerate([a, b, a, b])] + [(4, "A", 0.0, b()), (4, "B", 0.4, a())]
        numbers = voices.tell_apart(heard)
        self.assertEqual((numbers[4, "A"], numbers[4, "B"]), (2, 1))

    def test_short_speech_can_show_that_two_groups_are_one_person(self):
        def at(degrees):
            return [np.cos(np.radians(degrees)), np.sin(np.radians(degrees))]

        apart = [(i, "A", 12.0, at(20 if i % 2 else -20)) for i in range(4)]
        between = [(4 + i, "A", 1.4, at(1 if i % 2 else -1)) for i in range(40)]
        self.assertEqual(len(set(voices.tell_apart(apart).values())), 2)
        self.assertEqual(voices.tell_apart(apart + between), {})

    def test_nothing_heard(self):
        self.assertEqual(voices.tell_apart([]), {})

    def test_groups_match_the_plain_algorithm(self):
        """The shortcut in group() must give what recomputing everything at each step gives."""
        for _ in range(20):
            centres = rng.normal(size=(4, 8))
            vectors = centres[rng.integers(0, 4, 40)] + rng.normal(size=(40, 8)) * 0.6
            vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
            seconds = rng.uniform(1.5, 15, 40)
            groups = [[i] for i in range(40)]
            while len(groups) > 1:
                means = [seconds[g] @ vectors[g] for g in groups]
                means = [m / np.linalg.norm(m) for m in means]
                score, i, j = max((means[i] @ means[j], i, j) for i in range(len(groups)) for j in range(i))
                if score < voices.SAME_VOICE:
                    break
                groups[j] += groups.pop(i)
            self.assertEqual({frozenset(g) for g in voices.group(vectors, seconds)}, {frozenset(g) for g in groups})


class SharedMicrophoneTest(TransactionTestCase):
    def setUp(self):
        organization = Organization.objects.create(name="o")
        self.project = Project.objects.create(name="p", organization=organization)
        _, self.api_key = ApiKey.create(project=self.project, name="k")
        self.bot = Bot.objects.create(project=self.project, name="b", meeting_url="https://meet.google.com/abc-defg-hij", settings={"transcription_settings": {"openai": {"model": "m", "detect_shared_microphones": True}}})
        self.recording = Recording.objects.create(
            bot=self.bot,
            recording_type=RecordingTypes.AUDIO_AND_VIDEO,
            transcription_type=TranscriptionTypes.NON_REALTIME,
            transcription_provider=TranscriptionProviders.OPENAI,
            is_default_recording=True,
            state=RecordingStates.COMPLETE,
            transcription_state=RecordingTranscriptionStates.IN_PROGRESS,
        )
        self.room = Participant.objects.create(bot=self.bot, uuid="room", full_name="Room 5")
        self.solo = Participant.objects.create(bot=self.bot, uuid="solo", full_name="Lan")
        self.a, self.b, self.lan = person(), person(), person()

    def _say(self, participant, at, *parts):
        """parts: (label, person, text), 10 seconds each."""
        segments = [{"start": i * 10.0, "end": i * 10.0 + 10, "text": text, "speaker": label} for i, (label, _, text) in enumerate(parts)]
        return Utterance.objects.create(
            recording=self.recording,
            participant=participant,
            timestamp_ms=at * 1000,
            duration_ms=10000 * len(parts),
            transcription={"transcript": " ".join(p[2] for p in parts)},
            voices={"segments": segments, "embeddings": {label: {"seconds": 10.0, "embedding": says()} for label, says, _ in parts}},
        )

    def _meeting(self):
        self._say(self.room, 0, ("A", self.a, "one"))
        self._say(self.solo, 10, ("A", self.lan, "hello"))
        # Two labels of the server that are one person are joined
        self._say(self.room, 20, ("A", self.b, "two"), ("B", self.a, "three"), ("C", self.a, "four"))
        self._say(self.solo, 40, ("A", self.lan, "again"))
        self._say(self.room, 50, ("A", self.b, "five"))
        self._say(self.solo, 60, ("A", self.lan, "bye"))
        self._say(self.solo, 70, ("A", self.lan, "bye bye"))

    def _transcript(self, **params):
        response = self.client.get(f"/api/v1/bots/{self.bot.object_id}/transcript", params, headers={"Authorization": f"Token {self.api_key}"})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def _check(self, transcript):
        said = {u["timestamp_ms"] // 1000: u["voices"] for u in transcript}
        self.assertEqual(said[0], [{"voice": 1, "start_ms": 0, "end_ms": 10000, "text": "one"}])
        self.assertEqual(said[20], [{"voice": 2, "start_ms": 0, "end_ms": 10000, "text": "two"}, {"voice": 1, "start_ms": 10000, "end_ms": 30000, "text": "three four"}])
        self.assertEqual(said[50][0]["voice"], 2)
        self.assertEqual([said[t] for t in (10, 40, 60, 70)], [None] * 4)

    def test_transcript_tells_the_voices_of_the_room_apart(self):
        self._meeting()
        transcript = self._transcript()
        self._check(transcript)
        self.assertNotIn("embedding", str(transcript))

    def test_a_partial_transcript_uses_everything_said(self):
        self._meeting()
        since = timezone.now()
        self._say(self.room, 80, ("A", self.b, "six"))
        [last] = self._transcript(updated_after=since.isoformat())
        self.assertEqual(last["voices"][0]["voice"], 2)

    def test_vectors_are_deleted_when_the_transcription_ends(self):
        self._meeting()
        RecordingManager.set_recording_transcription_complete(self.recording)
        self.assertNotIn("embedding", str(list(Utterance.objects.values_list("voices", flat=True))))
        self._check(self._transcript())

    def test_vectors_are_deleted_when_the_transcription_fails_or_the_voices_cannot_be_told(self):
        self._meeting()
        with mock.patch("bots.voices.label", side_effect=ValueError):
            RecordingManager.set_recording_transcription_failed(self.recording, failure_data={})
        self.assertFalse(Utterance.objects.filter(voices__isnull=False).exists())

    def test_who_joins_again_keeps_their_number(self):
        self._say(self.room, 0, ("A", self.a, "one"))
        self._say(self.room, 10, ("A", self.b, "two"))
        again = Participant.objects.create(bot=self.bot, uuid="room2", full_name="Room 5")
        self._say(again, 20, ("A", self.b, "three"))
        self._say(again, 30, ("A", self.a, "four"))
        self.assertEqual([u["voices"][0]["voice"] for u in self._transcript()], [1, 2, 2, 1])

    # What is asked of the transcription server

    def _transcribe(self, *answers):
        Credentials.objects.get_or_create(project=self.project, credential_type=Credentials.CredentialTypes.OPENAI)
        utterance = Utterance.objects.create(recording=self.recording, participant=self.room, timestamp_ms=0, duration_ms=5000, audio_blob=b"\x00" * 100, sample_rate=16000)
        utterance.refresh_from_db()
        responses = [mock.Mock(status_code=status, text="", json=lambda body=body: body) for status, body in answers]
        with mock.patch.object(Credentials, "get_credentials", return_value={"api_key": "k"}), mock.patch("bots.tasks.process_utterance_task.pcm_to_mp3", return_value=b"mp3"), mock.patch("bots.tasks.process_utterance_task.requests.post", side_effect=responses) as post:
            transcription, failure = get_transcription_via_openai(utterance)
        self.assertIsNone(failure)
        return utterance, transcription, [call.kwargs["files"] for call in post.call_args_list]

    ANSWER = {"text": "xin chào", "segments": [{"start": 0.0, "end": 2.0, "text": "xin chào", "speaker": "A", "id": "seg_0"}], "speaker_embeddings": {"A": {"seconds": 1.8, "embedding": [1.0]}}}

    def test_voices_are_requested_and_kept_apart_from_the_transcription(self):
        utterance, transcription, [files] = self._transcribe((200, self.ANSWER))
        self.assertEqual((files["response_format"][1], files["include[]"][1]), ("diarized_json", "speaker_embeddings"))
        self.assertEqual(transcription, {"transcript": "xin chào"})
        self.assertEqual(utterance.voices, {"segments": [{"start": 0.0, "end": 2.0, "text": "xin chào", "speaker": "A"}], "embeddings": self.ANSWER["speaker_embeddings"]})

    def test_a_server_that_cannot_do_it_still_transcribes(self):
        utterance, transcription, requests = self._transcribe((400, {}), (200, {"text": "xin chào"}))
        self.assertNotIn("include[]", requests[1])
        self.assertEqual((transcription, utterance.voices), ({"transcript": "xin chào"}, None))
        utterance, transcription, _ = self._transcribe((200, {"text": "xin chào", "segments": []}))
        self.assertEqual((transcription, utterance.voices), ({"transcript": "xin chào"}, None))

    def test_a_late_utterance_brings_no_new_vectors(self):
        Recording.objects.filter(pk=self.recording.pk).update(transcription_state=RecordingTranscriptionStates.FAILED)
        utterance, transcription, _ = self._transcribe((200, self.ANSWER))
        self.assertEqual((transcription, utterance.voices), ({"transcript": "xin chào"}, None))

    def test_off_by_default(self):
        self.bot.settings = {"transcription_settings": {"openai": {"model": "m"}}}
        self.bot.save()
        self.recording.refresh_from_db()
        _, _, [files] = self._transcribe((200, {"text": "xin chào"}))
        self.assertFalse({"include[]", "response_format"} & set(files))

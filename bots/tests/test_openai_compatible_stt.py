"""
Tests for transcription through OpenAI-compatible servers (spec 001-openai-compatible-stt).
"""

from unittest import mock

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase, TransactionTestCase
from django.urls import reverse

from bots.models import (
    AudioChunk,
    Bot,
    Credentials,
    Organization,
    Participant,
    Project,
    Recording,
    RecordingStates,
    RecordingTranscriptionStates,
    TranscriptionFailureReasons,
    Utterance,
)
from bots.serializers import CreateBotSerializer
from bots.tasks.process_utterance_task import get_transcription_via_openai
from bots.transcription_utils import get_openai_base_url, openai_base_url_validation_error

User = get_user_model()


class OpenAIBaseUrlValidationTest(SimpleTestCase):
    def test_accepts_http_and_https_urls(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            self.assertIsNone(openai_base_url_validation_error("https://api.groq.com/openai/v1"))
            self.assertIsNone(openai_base_url_validation_error("http://whisper.internal:8000/v1"))

    def test_rejects_urls_without_http_scheme_or_host(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            for url in ["ftp://example.com/v1", "localhost:8000/v1", "/v1", "https://", "file:///etc/passwd"]:
                with self.subTest(url=url):
                    self.assertIsNotNone(openai_base_url_validation_error(url))

    def test_allowlist_limits_prefixes(self):
        with mock.patch.dict("os.environ", {"OPENAI_BASE_URL_PREFIX_ALLOWLIST": "https://api.openai.com/, https://api.groq.com/"}):
            self.assertIsNone(openai_base_url_validation_error("https://api.groq.com/openai/v1"))
            self.assertIsNone(openai_base_url_validation_error("https://api.openai.com/v1"))
            self.assertIsNotNone(openai_base_url_validation_error("http://169.254.169.254/latest"))
            self.assertIsNotNone(openai_base_url_validation_error("https://api.groq.com.evil.test/v1"))

    def test_resolution_order(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            self.assertEqual(get_openai_base_url({"api_key": "k"}), ("https://api.openai.com/v1", None))
        with mock.patch.dict("os.environ", {"OPENAI_BASE_URL": "https://proxy.example/v1/"}):
            self.assertEqual(get_openai_base_url({"api_key": "k"}), ("https://proxy.example/v1", None))
            self.assertEqual(get_openai_base_url({"api_key": "k", "base_url": "https://stt.example/v1/"}), ("https://stt.example/v1", None))

    def test_disallowed_project_base_url_returns_error(self):
        with mock.patch.dict("os.environ", {"OPENAI_BASE_URL_PREFIX_ALLOWLIST": "https://api.groq.com/"}):
            base_url, error = get_openai_base_url({"api_key": "k", "base_url": "http://10.0.0.5/v1"})
        self.assertIsNone(base_url)
        self.assertIsNotNone(error)


class OpenAICompatibleTranscriptionTest(TransactionTestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Org")
        self.project = Project.objects.create(name="Proj", organization=self.org)
        self.bot = Bot.objects.create(
            project=self.project,
            meeting_url="https://example.com/meet",
            settings={"transcription_settings": {"openai": {"model": "Systran/faster-whisper-large-v3"}}},
        )
        self.rec = Recording.objects.create(
            bot=self.bot,
            recording_type=1,
            transcription_type=1,
            state=RecordingStates.COMPLETE,
            transcription_state=RecordingTranscriptionStates.IN_PROGRESS,
            transcription_provider=4,  # TranscriptionProviders.OPENAI
        )
        participant = Participant.objects.create(bot=self.bot, uuid="p-1")
        chunk = AudioChunk.objects.create(recording=self.rec, participant=participant, audio_blob=b"pcm", timestamp_ms=0, duration_ms=100, sample_rate=16000)
        self.utt = Utterance.objects.create(recording=self.rec, participant=participant, audio_chunk=chunk, timestamp_ms=0, duration_ms=100)
        self.utt.refresh_from_db()
        self.creds = Credentials.objects.create(project=self.project, credential_type=Credentials.CredentialTypes.OPENAI)

    @mock.patch.dict("os.environ", {"OPENAI_BASE_URL": "https://env.example/v1"})
    @mock.patch("bots.tasks.process_utterance_task.requests.post")
    @mock.patch("bots.tasks.process_utterance_task.pcm_to_mp3", return_value=b"mp3")
    def test_project_base_url_overrides_env_and_sends_model(self, mock_pcm, mock_post):
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {"text": "xin chào"}
        self.creds.set_credentials({"api_key": "local-key", "base_url": "http://whisper.internal:8000/v1"})

        tx, failure = get_transcription_via_openai(self.utt)

        self.assertIsNone(failure)
        self.assertEqual(tx, {"transcript": "xin chào"})
        args, kwargs = mock_post.call_args
        self.assertEqual(args[0], "http://whisper.internal:8000/v1/audio/transcriptions")
        self.assertEqual(kwargs["headers"], {"Authorization": "Bearer local-key"})
        self.assertEqual(kwargs["files"]["model"], (None, "Systran/faster-whisper-large-v3"))

    @mock.patch("bots.tasks.process_utterance_task.requests.post")
    @mock.patch("bots.tasks.process_utterance_task.pcm_to_mp3", return_value=b"mp3")
    def test_disallowed_stored_base_url_is_not_called(self, mock_pcm, mock_post):
        self.creds.set_credentials({"api_key": "k", "base_url": "http://169.254.169.254/v1"})

        with mock.patch.dict("os.environ", {"OPENAI_BASE_URL_PREFIX_ALLOWLIST": "https://api.groq.com/"}):
            tx, failure = get_transcription_via_openai(self.utt)

        self.assertIsNone(tx)
        self.assertEqual(failure["reason"], TranscriptionFailureReasons.CREDENTIALS_INVALID)
        mock_post.assert_not_called()


class OpenAIModelFreeTextTest(SimpleTestCase):
    def _validate(self, settings):
        serializer = CreateBotSerializer(data={"meeting_url": "https://zoom.us/j/123456789", "bot_name": "Test Bot"})
        return serializer.validate_transcription_settings(settings)

    def test_any_model_name_is_accepted(self):
        validated = self._validate({"openai": {"model": "whisper-large-v3"}})
        self.assertEqual(validated["openai"]["model"], "whisper-large-v3")

    def test_empty_model_name_is_rejected(self):
        from rest_framework import serializers

        with self.assertRaises(serializers.ValidationError):
            self._validate({"openai": {"model": ""}})


class OpenAICredentialsViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.organization = Organization.objects.create(name="Org")
        self.user = User.objects.create_user(username="u", email="u@example.com", password="pw", organization=self.organization)
        self.project = Project.objects.create(name="Proj", organization=self.organization)
        self.client.force_login(self.user)
        self.url = reverse("projects:create-credentials", args=[self.project.object_id])

    def _post(self, **fields):
        return self.client.post(self.url, {"credential_type": Credentials.CredentialTypes.OPENAI, **fields})

    def _stored(self):
        return Credentials.objects.get(project=self.project, credential_type=Credentials.CredentialTypes.OPENAI).get_credentials()

    def test_saves_api_key_only_as_before(self):
        response = self._post(api_key="sk-1", base_url="")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._stored(), {"api_key": "sk-1"})

    def test_saves_normalized_base_url_and_clears_it(self):
        response = self._post(api_key="sk-1", base_url=" https://api.groq.com/openai/v1/ ")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._stored(), {"api_key": "sk-1", "base_url": "https://api.groq.com/openai/v1"})
        self.assertContains(response, "https://api.groq.com/openai/v1")

        self._post(api_key="sk-2")
        self.assertEqual(self._stored(), {"api_key": "sk-2"})

    def test_rejects_invalid_base_url(self):
        response = self._post(api_key="sk-1", base_url="localhost:8000/v1")
        self.assertEqual(response.status_code, 400)

    @mock.patch.dict("os.environ", {"OPENAI_BASE_URL_PREFIX_ALLOWLIST": "https://api.openai.com/"})
    def test_rejects_base_url_outside_allowlist(self):
        response = self._post(api_key="sk-1", base_url="http://10.0.0.5:8000/v1")
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("base_url", self._stored() or {})

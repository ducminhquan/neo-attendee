from unittest import mock

from django.test import SimpleTestCase

from bots.bot_controller.bot_controller import BotController
from bots.models import TranscriptionProviders, TranscriptionSettings
from bots.serializers import CreateBotSerializer


def _controller(provider, openai_settings, sample_rate=48000):
    controller = BotController.__new__(BotController)
    controller.bot_in_db = mock.Mock(transcription_settings=TranscriptionSettings({"openai": openai_settings}))
    controller.get_recording_transcription_provider = lambda: provider
    controller.get_per_participant_audio_sample_rate = lambda: sample_rate
    return controller


class OpenAIUtteranceLimitTests(SimpleTestCase):
    def test_defaults_unchanged(self):
        c = _controller(TranscriptionProviders.OPENAI, {"model": "zipformer-vi"})
        self.assertEqual(c.non_streaming_audio_silence_duration_limit(), 3)
        self.assertEqual(c.non_streaming_audio_utterance_size_limit(), 19200000)

    def test_openai_settings_shorten_utterances(self):
        c = _controller(TranscriptionProviders.OPENAI, {"model": "m", "silence_duration_seconds": 0.7, "max_utterance_seconds": 15})
        self.assertEqual(c.non_streaming_audio_silence_duration_limit(), 0.7)
        self.assertEqual(c.non_streaming_audio_utterance_size_limit(), 15 * 48000 * 2)

    def test_other_providers_ignore_openai_settings(self):
        c = _controller(TranscriptionProviders.DEEPGRAM, {"model": "m", "silence_duration_seconds": 0.7, "max_utterance_seconds": 15})
        self.assertEqual(c.non_streaming_audio_silence_duration_limit(), 3)
        self.assertEqual(c.non_streaming_audio_utterance_size_limit(), 19200000)

    def test_sarvam_keeps_its_limits(self):
        c = _controller(TranscriptionProviders.SARVAM, {})
        self.assertEqual(c.non_streaming_audio_silence_duration_limit(), 1)
        self.assertEqual(c.non_streaming_audio_utterance_size_limit(), 1920000)


class OpenAIUtteranceSchemaTests(SimpleTestCase):
    def _errors(self, openai):
        s = CreateBotSerializer(data={"meeting_url": "https://meet.google.com/abc-defg-hij", "bot_name": "B", "transcription_settings": {"openai": openai}})
        s.is_valid()
        return s.errors.get("transcription_settings")

    def test_accepts_valid_values(self):
        self.assertIsNone(self._errors({"model": "m", "silence_duration_seconds": 0.7, "max_utterance_seconds": 15}))

    def test_rejects_out_of_range(self):
        self.assertIsNotNone(self._errors({"model": "m", "silence_duration_seconds": 0.1}))
        self.assertIsNotNone(self._errors({"model": "m", "max_utterance_seconds": 2}))

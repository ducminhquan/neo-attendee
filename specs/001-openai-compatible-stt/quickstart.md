# Quickstart: validate OpenAI-compatible STT

1. Run tests: `python manage.py test bots.tests.test_openai_compatible_stt bots.tests.test_process_utterance_task`.
2. Manual (optional): start a compatible server, e.g. `docker run -p 8000:8000 ghcr.io/speaches-ai/speaches:latest-cpu`.
3. In Settings > Credentials > OpenAI, set API key `x` and Base URL `http://<host>:8000/v1`.
4. Create a bot with `"transcription_settings": {"openai": {"model": "Systran/faster-whisper-small"}}` and join a meeting.
5. Expected: utterances get transcripts; server logs show `POST /v1/audio/transcriptions`.
6. Set `OPENAI_BASE_URL_PREFIX_ALLOWLIST=https://api.openai.com/` and retry saving the base URL: expect a 400 with an explanation.

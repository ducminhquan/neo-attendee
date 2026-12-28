"""
Redis storage for the CAPTCHA that a bot is waiting for a person to answer.

The bot saves it and removes it, the web server only reads it. It is worthless once the bot has stopped waiting, so it isn't
kept in the database and expires on its own if the bot dies. The answer goes to the bot as a command, see answer_bot_captcha.
"""

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

import redis
from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone
from django.utils.dateparse import parse_datetime


@dataclass(frozen=True)
class Captcha:
    id: str
    image_base64: str
    previous_answer_was_wrong: bool
    expires_at: datetime


class CaptchaStore:
    CONNECT_TIMEOUT_SECONDS = 2

    def __init__(self, socket_timeout_seconds: float | None = None):
        # A short-lived client, for the same reason as in PerParticipantVideoSnapshotStore. Use it as a context manager.
        self._redis_client = redis.from_url(settings.REDIS_URL_WITH_PARAMS, socket_connect_timeout=self.CONNECT_TIMEOUT_SECONDS, socket_timeout=socket_timeout_seconds)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self._redis_client.close()

    @staticmethod
    def _key(bot_id: int) -> str:
        return f"captcha:{bot_id}"

    def save(self, bot_id: int, captcha_id: str, image_base64: str, previous_answer_was_wrong: bool, seconds_left: float):
        seconds_left = max(1, int(seconds_left))
        captcha = Captcha(id=captcha_id, image_base64=image_base64, previous_answer_was_wrong=previous_answer_was_wrong, expires_at=timezone.now() + timedelta(seconds=seconds_left))
        self._redis_client.set(self._key(bot_id), json.dumps(asdict(captcha), cls=DjangoJSONEncoder), ex=seconds_left)

    def get(self, bot_id: int) -> Captcha | None:
        raw_captcha = self._redis_client.get(self._key(bot_id))
        if raw_captcha is None:
            return None
        captcha = json.loads(raw_captcha)
        return Captcha(**{**captcha, "expires_at": parse_datetime(captcha["expires_at"])})

    def delete(self, bot_id: int):
        self._redis_client.delete(self._key(bot_id))

import os

DEFAULT_BOT_MAX_EXECUTION_SECONDS = 4 * 3600
MARGIN_SECONDS = 3600


def bot_max_execution_seconds(bot) -> int:
    """How long a bot process may run before it is stopped from outside.

    A bot normally leaves by itself (the meeting ends, or automatic_leave_settings.max_uptime_seconds), so this is a
    safety net: the bot's own max uptime plus an hour, or BOT_MAX_EXECUTION_SECONDS (4 hours by default).
    """
    max_uptime = bot.automatic_leave_settings().get("max_uptime_seconds")
    if max_uptime is not None:
        return int(max_uptime) + MARGIN_SECONDS
    return int(os.getenv("BOT_MAX_EXECUTION_SECONDS", str(DEFAULT_BOT_MAX_EXECUTION_SECONDS)))

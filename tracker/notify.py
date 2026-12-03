"""Send push notifications through ntfy.sh."""

from . import config
from .http import post_json

MAX_MESSAGE = 3800  # ntfy's limit is 4096 bytes


def send(title, message, urgent=False, tags=None, click="", dry_run=False):
    payload = {
        "topic": config.NTFY_TOPIC,
        "title": title[:250],
        "message": _trim(message),
        "priority": 5 if urgent else 3,
        "tags": tags or [],
    }
    if click:
        payload["click"] = click
    if dry_run:
        print(f"[dry run] {payload['title']}\n{payload['message']}\n")
        return
    if not config.NTFY_TOPIC:
        raise RuntimeError("NTFY_TOPIC secret is not set")
    post_json(config.NTFY_SERVER, payload)


def _trim(message):
    data = message.encode("utf-8")
    if len(data) <= MAX_MESSAGE:
        return message
    return data[:MAX_MESSAGE].decode("utf-8", "ignore") + "…"

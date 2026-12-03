"""Remembers what was already sent. Saved in the repo by each run."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATE_FILE = Path(__file__).resolve().parent.parent / "state" / "state.json"
KEEP_DAYS = 10


def load(path=STATE_FILE):
    try:
        data = json.loads(Path(path).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}
    data.setdefault("sent", {})
    data.setdefault("held", [])
    data.setdefault("failures", {})
    data.setdefault("last_digest", "")
    data.setdefault("status", {})
    data.setdefault("history", [])
    return data


def save(data, path=STATE_FILE):
    cutoff = datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)
    data["sent"] = {
        k: v for k, v in data["sent"].items()
        if datetime.fromisoformat(v) >= cutoff
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def is_new(data, alert):
    if alert.key in data["sent"]:
        return False
    return not any(ref in data["sent"] for ref in alert.replaces)


def mark_sent(data, alert, now):
    data["sent"][alert.key] = now.astimezone(timezone.utc).isoformat()


def add_history(data, alert, now, keep=50):
    data["history"].insert(0, {
        "time": now.isoformat(), "title": alert.title,
        "message": alert.message, "urgent": alert.urgent, "link": alert.click,
    })
    del data["history"][keep:]

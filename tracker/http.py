"""Tiny HTTP helpers built on the standard library."""

import json
import time
import urllib.error
import urllib.request

from . import config


def get(url, accept="application/json", timeout=30, retries=2):
    last_error = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            url, headers={"User-Agent": config.USER_AGENT, "Accept": accept}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError) as err:
            last_error = err
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
    raise last_error


def get_json(url, accept="application/json", timeout=30):
    raw = get(url, accept=accept, timeout=timeout)
    # 511 sends a UTF-8 byte order mark in front of its JSON.
    return json.loads(raw.decode("utf-8-sig"))


def post_json(url, payload, timeout=30):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": config.USER_AGENT, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status

"""Local news headlines about storms, flooding, outages and closures."""

import hashlib
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

from . import config
from .http import get
from .models import Alert


def fetch_items():
    """Fetch every feed; return (items, errors). One bad feed doesn't stop the rest."""
    items, errors = [], []
    for name, url in config.NEWS_FEEDS.items():
        try:
            items += parse_feed(get(url, accept="application/rss+xml, application/xml"), name)
        except Exception as err:
            errors.append(f"{name}: {type(err).__name__}: {err}"[:200])
    if errors and not items and len(errors) == len(config.NEWS_FEEDS):
        raise RuntimeError("; ".join(errors))
    return items, errors


def parse_feed(raw, source):
    root = ET.fromstring(raw)
    items = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        summary = (item.findtext("description") or "").strip()
        published = None
        date_text = item.findtext("pubDate")
        if date_text:
            try:
                published = parsedate_to_datetime(date_text)
            except (TypeError, ValueError):
                published = None
        items.append({"source": source, "title": title, "link": link,
                      "summary": summary, "published": published})
    return items


def relevant(items, now=None, max_age_hours=48):
    now = now or datetime.now(timezone.utc)
    seen_titles = set()
    out = []
    for item in items:
        text = f"{item['title']} {item['summary']}".lower()
        if not any(word in text for word in config.NEWS_KEYWORDS):
            continue
        if item["published"] and now - item["published"] > timedelta(hours=max_age_hours):
            continue
        title_key = item["title"].lower()[:80]
        if title_key in seen_titles:  # same story from two feeds
            continue
        seen_titles.add(title_key)
        out.append(item)
    return out


def parse_alerts(items, now=None, limit=3):
    alerts = []
    for item in relevant(items, now)[:limit]:
        ident = hashlib.sha1((item["link"] or item["title"]).encode()).hexdigest()[:12]
        alerts.append(Alert(
            key=f"news:{ident}",
            title=f"Local news: {item['title']}"[:200],
            message=f"From {item['source']}. Tap to read.",
            tags=["newspaper"],
            click=item["link"],
        ))
    return alerts

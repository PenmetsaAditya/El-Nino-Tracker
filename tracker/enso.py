"""NOAA Climate Prediction Center: current El Niño status (updated monthly)."""

import html
import re

from .http import get

URL = "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml"


def fetch_status():
    page = get(URL, accept="text/html").decode("utf-8", "replace")
    return parse_status(page)


def parse_status(page):
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    text = " ".join(text.split())
    status = re.search(r"ENSO Alert System Status:\s*(.+?)(?:Synopsis|$)", text)
    synopsis = re.search(r"Synopsis:\s*(.+?\.)(?:\s|$)", text)
    parts = []
    if status:
        parts.append(status.group(1).strip())
    if synopsis:
        parts.append(synopsis.group(1).strip())
    return " ".join(parts)[:400]

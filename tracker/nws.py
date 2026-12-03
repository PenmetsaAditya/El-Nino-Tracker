"""National Weather Service: active alerts, forecast and rain totals."""

import re
from datetime import datetime, timedelta, timezone

from . import config
from .advice import advice_for, format_advice
from .http import get_json
from .models import Alert

BASE = "https://api.weather.gov"
GEO = "application/geo+json"


def fetch_alerts():
    url = f"{BASE}/alerts/active?point={config.HOME_LAT},{config.HOME_LON}"
    return parse_alerts(get_json(url, accept=GEO))


def parse_alerts(data):
    alerts = []
    for feature in data.get("features", []):
        p = feature.get("properties", {})
        if p.get("messageType") == "Cancel" or p.get("status") != "Actual":
            continue
        event = p.get("event", "Weather alert")
        urgent = p.get("severity") in ("Severe", "Extreme") or "Warning" in event
        body = p.get("headline") or event
        instruction = (p.get("instruction") or "").strip()
        if instruction:
            body += "\n\nNWS says: " + _short(instruction, 400)
        body += format_advice(advice_for(event))
        alerts.append(Alert(
            key=f"nws:{p.get('id')}",
            title=event,
            message=body,
            urgent=urgent,
            tags=["warning"] if urgent else ["cloud_with_rain"],
            replaces=[f"nws:{r.get('identifier') or r.get('@id')}" for r in p.get("references", [])],
        ))
    return alerts


def fetch_point():
    return get_json(f"{BASE}/points/{config.HOME_LAT},{config.HOME_LON}", accept=GEO)


def fetch_forecast(point):
    url = point["properties"]["forecast"]
    return get_json(url, accept=GEO)["properties"]["periods"]


def fetch_grid(point):
    return get_json(point["properties"]["forecastGridData"], accept=GEO)


_DURATION = re.compile(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?)?")


def _interval(valid_time):
    start_text, duration = valid_time.split("/")
    start = datetime.fromisoformat(start_text)
    m = _DURATION.fullmatch(duration)
    days, hours = (int(x) if x else 0 for x in m.groups()) if m else (0, 1)
    return start, timedelta(days=days, hours=hours)


def rain_totals(grid, now=None):
    """Forecast rain in inches for the next 24 and 72 hours."""
    now = now or datetime.now(timezone.utc)
    values = grid["properties"]["quantitativePrecipitation"]["values"]
    totals = {24: 0.0, 72: 0.0}
    for item in values:
        start, length = _interval(item["validTime"])
        mm = item.get("value") or 0.0
        end = start + length
        for hours in totals:
            window_end = now + timedelta(hours=hours)
            overlap = (min(end, window_end) - max(start, now)).total_seconds()
            if overlap > 0 and length.total_seconds() > 0:
                totals[hours] += mm * overlap / length.total_seconds() / 25.4
    return {h: round(v, 2) for h, v in totals.items()}


def heavy_rain_alert(totals, today):
    if totals[24] < config.HEAVY_RAIN_24H_INCHES:
        return None
    return Alert(
        key=f"rain:{today}",
        title=f"Heavy rain: {totals[24]} in. expected in 24 hours",
        message=(
            f"About {totals[24]} in. of rain in the next 24 hours and "
            f"{totals[72]} in. over 3 days in {config.HOME_NAME}."
            + format_advice(advice_for("heavy rain"))
        ),
        tags=["umbrella"],
    )


def _short(text, limit):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"

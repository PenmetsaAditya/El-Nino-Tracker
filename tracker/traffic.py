"""511 SF Bay traffic events: incidents and road closures near Morgan Hill."""

import urllib.parse

from . import config
from .advice import advice_for, format_advice
from .geo import first_point, miles_between
from .http import get_json
from .models import Alert


def fetch_events():
    query = urllib.parse.urlencode({
        "api_key": config.API_511_KEY,
        "format": "json",
        "status": "ACTIVE",
    })
    # 511 answers 406 Not Acceptable to "Accept: application/json".
    return get_json(f"https://api.511.org/traffic/events?{query}", accept="*/*")


def nearby_events(data):
    """Active events near home, each with its distance in miles."""
    found = []
    for event in data.get("events", []):
        point = first_point(event.get("geography"))
        if not point:
            continue
        miles = miles_between(config.HOME_LAT, config.HOME_LON, *point)
        roads = " ".join(r.get("name", "") for r in event.get("roads", []) or []).upper()
        on_route = any(name in roads for name in config.COMMUTE_ROADS)
        if miles <= config.TRAFFIC_RADIUS_MILES or (on_route and miles <= config.COMMUTE_RADIUS_MILES):
            found.append((event, round(miles, 1)))
    found.sort(key=lambda pair: pair[1])
    return found


def parse_alerts(data):
    alerts = []
    for event, miles in nearby_events(data):
        severity = (event.get("severity") or "UNKNOWN").upper()
        kind = (event.get("event_type") or "").upper()
        headline = event.get("headline") or "Traffic event"
        closure = "CLOS" in headline.upper() or any(
            (r.get("state") or "").upper() == "CLOSED" for r in event.get("roads", []) or []
        )
        # Planned construction is noise unless it closes a road.
        if kind == "CONSTRUCTION" and not closure:
            continue
        if severity == "MINOR" and not closure:
            continue
        label = "Road closure" if closure else "Traffic incident"
        alerts.append(Alert(
            key=f"511:{event.get('id')}",
            title=f"{label}, {miles} mi away",
            message=headline + format_advice(advice_for("closure" if closure else "incident")),
            urgent=severity == "MAJOR",
            tags=["construction"] if closure else ["car"],
        ))
    return alerts

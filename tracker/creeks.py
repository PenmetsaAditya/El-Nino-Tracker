"""USGS creek gauges: flow (cubic feet per second) and water height (feet)."""

from datetime import datetime, timedelta

from . import config
from .advice import advice_for, format_advice
from .http import get_json
from .models import Alert

FLOW, HEIGHT = "00060", "00065"


def fetch_readings():
    sites = ",".join(config.CREEK_GAUGES)
    url = (
        "https://waterservices.usgs.gov/nwis/iv/?format=json"
        f"&sites={sites}&parameterCd={FLOW},{HEIGHT}&period=PT6H&siteStatus=all"
    )
    return parse_readings(get_json(url))


def parse_readings(data):
    """Return {site: {"flow": [(time, value)], "height": [...]}}, oldest first."""
    out = {}
    for series in data.get("value", {}).get("timeSeries", []):
        site = series["sourceInfo"]["siteCode"][0]["value"]
        code = series["variable"]["variableCode"][0]["value"]
        kind = "flow" if code == FLOW else "height" if code == HEIGHT else None
        if not kind:
            continue
        points = []
        for block in series.get("values", []):
            for v in block.get("value", []):
                try:
                    value = float(v["value"])
                except (TypeError, ValueError):
                    continue
                if value < 0:  # USGS uses -999999 for missing data
                    continue
                points.append((datetime.fromisoformat(v["dateTime"]), value))
        points.sort()
        out.setdefault(site, {})[kind] = points
    return out


def rise_over(points, hours=3):
    if len(points) < 2:
        return 0.0
    latest_time, latest = points[-1]
    earlier = [v for t, v in points if t <= latest_time - timedelta(hours=hours)]
    base = earlier[-1] if earlier else points[0][1]
    return latest - base


def parse_alerts(readings, today):
    alerts = []
    for site, kinds in readings.items():
        name = config.CREEK_GAUGES.get(site, f"USGS gauge {site}")
        flow = kinds.get("flow") or []
        height = kinds.get("height") or []
        reasons = []
        if flow and flow[-1][1] >= config.CREEK_FLOW_ALERT_CFS:
            reasons.append(f"flow is {flow[-1][1]:,.0f} cubic feet per second")
        rise = rise_over(height)
        if rise >= config.CREEK_RISE_ALERT_FT:
            reasons.append(f"water rose {rise:.1f} ft in 3 hours")
        if reasons:
            alerts.append(Alert(
                key=f"creek:{site}:{today}",
                title=f"{name} is running high",
                message=f"{name}: " + " and ".join(reasons) + "."
                + format_advice(advice_for("creek")),
                urgent=True,
                tags=["ocean"],
                click=f"https://waterdata.usgs.gov/monitoring-location/USGS-{site}/",
            ))
    return alerts


def summary_lines(readings):
    lines = []
    for site, kinds in readings.items():
        name = config.CREEK_GAUGES.get(site, site)
        parts = []
        if kinds.get("flow"):
            parts.append(f"{kinds['flow'][-1][1]:,.0f} cfs")
        if kinds.get("height"):
            parts.append(f"{kinds['height'][-1][1]:.1f} ft")
        if parts:
            lines.append(f"{name}: {', '.join(parts)}")
    return lines

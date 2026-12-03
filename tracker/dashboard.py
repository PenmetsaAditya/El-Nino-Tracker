"""Writes docs/data.json, which the GitHub Pages dashboard (docs/index.html) reads."""

import json
from pathlib import Path

from . import config

DATA_FILE = Path(__file__).resolve().parent.parent / "docs" / "data.json"


def snapshot(run):
    current = [
        {"title": a.title, "message": a.message, "urgent": a.urgent,
         "kind": a.key.split(":")[0], "link": a.click}
        for a in run.alerts
    ]
    return {
        "updated": run.now.isoformat(),
        "home": config.HOME_NAME,
        "enso": run.info.get("enso") or run.data.get("enso") or "",
        "rain": run.info.get("rain"),
        "forecast": [
            {"name": p.get("name"), "short": p.get("shortForecast"),
             "temp": p.get("temperature"), "unit": p.get("temperatureUnit"),
             "rainChance": (p.get("probabilityOfPrecipitation") or {}).get("value")}
            for p in (run.info.get("forecast") or [])[:6]
        ],
        "current": current,
        "creeks": run.info.get("creeks") or [],
        "news": run.info.get("news") or [],
        "history": run.data.get("history", [])[:25],
        "sources": {
            name: {"ok": bool(s.get("ok")), "error": s.get("error", "")}
            for name, s in sorted(run.data.get("status", {}).items())
        },
        "settings": {
            "trafficMiles": config.TRAFFIC_RADIUS_MILES,
            "powerMiles": config.POWER_RADIUS_MILES,
        },
    }


def write(run, path=DATA_FILE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snapshot(run), indent=1, default=str) + "\n")

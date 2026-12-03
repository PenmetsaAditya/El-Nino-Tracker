"""Run one check: fetch every source, send new alerts, and the 7 AM summary.

Usage:
    python -m tracker.main            # normal run (GitHub Actions every 15 min)
    python -m tracker.main --test     # also send a test notification
    python -m tracker.main --digest   # send the daily summary now
    python -m tracker.main --dry-run  # print instead of sending
"""

import argparse
import sys
import traceback
from datetime import datetime

from . import config, creeks, dashboard, enso, news, notify, nws, power, state, traffic


def in_quiet_hours(now):
    return now.hour >= config.QUIET_START_HOUR or now.hour < config.QUIET_END_HOUR


class Run:
    def __init__(self, now, data, dry_run):
        self.now = now
        self.data = data
        self.dry_run = dry_run
        self.alerts = []
        self.info = {}  # facts for the daily summary

    def source(self, name, fn):
        """Run one data source; record whether it worked."""
        status = {"checked": self.now.isoformat()}
        try:
            result = fn()
            status["ok"] = True
            self.data["failures"][name] = 0
            return result
        except Exception as err:
            status["ok"] = False
            status["error"] = f"{type(err).__name__}: {err}"[:300]
            traceback.print_exc()
            count = self.data["failures"].get(name, 0) + 1
            self.data["failures"][name] = count
            if count == config.SOURCE_FAILURE_NOTICE_AFTER:
                self.send(f"Tracker: {name} data is not loading",
                          f"The {name} source has failed {count} checks in a row "
                          f"(about {count * 15} minutes). Last error: {status['error']}",
                          tags=["warning"])
            return None
        finally:
            self.data["status"][name] = {**self.data["status"].get(name, {}), **status}

    def send(self, title, message, urgent=False, tags=None, click=""):
        notify.send(title, message, urgent=urgent, tags=tags, click=click, dry_run=self.dry_run)


def collect(run):
    today = run.now.date().isoformat()

    nws_alerts = run.source("NWS alerts", nws.fetch_alerts)
    if nws_alerts is not None:
        run.alerts += nws_alerts
        run.info["nws"] = [a.title for a in nws_alerts]

    point = run.source("NWS forecast", nws.fetch_point)
    if point:
        run.info["forecast"] = run.source("NWS forecast", lambda: nws.fetch_forecast(point)) or []
        grid = run.source("NWS rain totals", lambda: nws.fetch_grid(point))
        if grid:
            totals = nws.rain_totals(grid)
            run.info["rain"] = totals
            rain = nws.heavy_rain_alert(totals, today)
            if rain:
                run.alerts.append(rain)

    if config.API_511_KEY:
        events = run.source("511 traffic", traffic.fetch_events)
        if events is not None:
            traffic_alerts = traffic.parse_alerts(events)
            run.alerts += traffic_alerts
            run.info["traffic"] = [a.title + ": " + a.message.split("\n")[0] for a in traffic_alerts]
    else:
        run.data["status"]["511 traffic"] = {"ok": False, "error": "API_511_KEY secret not set"}

    outages = run.source("Power outages", power.fetch_outages)
    if outages is not None:
        features, fields = outages
        run.data["status"]["Power outages"]["fields"] = fields
        power_alerts = power.parse_alerts(features)
        run.alerts += power_alerts
        run.info["power"] = len(power_alerts)

    readings = run.source("USGS creeks", creeks.fetch_readings)
    if readings is not None:
        run.alerts += creeks.parse_alerts(readings, today)
        run.info["creeks"] = creeks.summary_lines(readings)

    feed = run.source("Local news", news.fetch_items)
    if feed is not None:
        items, errors = feed
        if errors:
            run.data["status"]["Local news"]["feed_errors"] = errors
        news_alerts = news.parse_alerts(items)
        run.alerts += news_alerts
        run.info["news"] = [{"title": i["title"], "link": i["link"], "source": i["source"]}
                            for i in news.relevant(items)[:8]]


def deliver(run):
    quiet = in_quiet_hours(run.now)
    for alert in run.alerts:
        if not state.is_new(run.data, alert):
            state.mark_sent(run.data, alert, run.now)  # remember updates too
            continue
        if quiet and not alert.urgent:
            run.data["held"].append({"title": alert.title, "message": alert.message})
        else:
            run.send(alert.title, alert.message, alert.urgent, alert.tags, alert.click)
        state.mark_sent(run.data, alert, run.now)
        state.add_history(run.data, alert, run.now)


def build_digest(run, enso_status):
    lines = []
    if enso_status:
        lines.append(f"El Niño: {enso_status}")
    rain = run.info.get("rain")
    if rain:
        lines.append(f"Rain forecast: {rain[24]} in. next 24 h, {rain[72]} in. next 3 days.")
    forecast = run.info.get("forecast") or []
    if forecast:
        lines.append("")
        lines.append("Next 3 days:")
        for period in forecast[:6]:
            lines.append(f"- {period['name']}: {period['shortForecast']}, {period['temperature']}°{period['temperatureUnit']}")
    lines.append("")
    if "nws" in run.info:
        titles = sorted(set(run.info["nws"]))
        lines.append("Active warnings: " + (", ".join(titles) if titles else "none"))
    traffic_lines = run.info.get("traffic")
    if traffic_lines is not None:
        lines.append(f"Traffic near you: {len(traffic_lines)} incident(s) or closure(s)")
        lines += [f"- {t}" for t in traffic_lines[:3]]
    if "power" in run.info:
        lines.append(f"Power outages within {config.POWER_RADIUS_MILES} mi: {run.info['power']}")
    if run.info.get("creeks"):
        lines.append("Creeks: " + "; ".join(run.info["creeks"]))
    if run.info.get("news"):
        lines.append("")
        lines.append("Local news:")
        lines += [f"- {n['title']}" for n in run.info["news"][:3]]
    held = run.data["held"]
    if held:
        lines.append("")
        lines.append("Overnight alerts:")
        lines += [f"- {h['title']}" for h in held[:8]]
    failing = [name for name, s in run.data["status"].items() if not s.get("ok")]
    if failing:
        lines.append("")
        lines.append("Not loading right now: " + ", ".join(sorted(failing)))
    return "\n".join(lines)


def maybe_digest(run, force=False):
    today = run.now.date().isoformat()
    due = config.DIGEST_HOUR <= run.now.hour < 12 and run.data["last_digest"] != today
    if not (force or due):
        return
    enso_status = run.source("NOAA El Niño status", enso.fetch_status)
    if enso_status:
        run.data["enso"] = enso_status
        run.info["enso"] = enso_status
    title = f"{config.HOME_NAME} daily outlook, {run.now:%a %b} {run.now.day}"
    run.send(title, build_digest(run, enso_status), tags=["sunrise"])
    run.data["held"] = []
    run.data["last_digest"] = today


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--digest", action="store_true")
    args = parser.parse_args(argv)

    now = datetime.now(config.TIMEZONE)
    data = state.load()
    run = Run(now, data, args.dry_run)

    if args.test:
        run.send("El Niño tracker test", "Test alert: your Morgan Hill tracker can reach your phone.",
                 tags=["white_check_mark"])

    collect(run)
    deliver(run)
    maybe_digest(run, force=args.digest)

    if run.info.get("enso") is None and data.get("enso"):
        run.info["enso"] = data["enso"]
    if not args.dry_run:
        state.save(data)
        dashboard.write(run)
    return 0


if __name__ == "__main__":
    sys.exit(main())

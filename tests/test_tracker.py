import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import json
import tempfile

from tracker import config, creeks, dashboard, enso, main, news, nws, power, state, traffic
from tracker.models import Alert

PT = config.TIMEZONE


def nws_feature(id_, event, severity="Moderate", refs=(), message_type="Alert"):
    return {"properties": {
        "id": id_, "event": event, "severity": severity, "status": "Actual",
        "messageType": message_type, "headline": f"{event} for Santa Clara County",
        "instruction": "Turn around, don't drown.",
        "references": [{"identifier": r} for r in refs],
    }}


class NwsTests(unittest.TestCase):
    def test_warning_is_urgent_with_advice(self):
        alerts = nws.parse_alerts({"features": [nws_feature("a1", "Flood Warning")]})
        self.assertEqual(len(alerts), 1)
        self.assertTrue(alerts[0].urgent)
        self.assertIn("What to do", alerts[0].message)
        self.assertIn("NWS says", alerts[0].message)

    def test_advisory_not_urgent_and_cancel_skipped(self):
        data = {"features": [
            nws_feature("a2", "Wind Advisory"),
            nws_feature("a3", "Flood Watch", message_type="Cancel"),
        ]}
        alerts = nws.parse_alerts(data)
        self.assertEqual([a.title for a in alerts], ["Wind Advisory"])
        self.assertFalse(alerts[0].urgent)

    def test_rain_totals(self):
        now = datetime(2026, 12, 3, 0, tzinfo=timezone.utc)
        grid = {"properties": {"quantitativePrecipitation": {"values": [
            {"validTime": "2026-12-03T00:00:00+00:00/PT6H", "value": 25.4},
            {"validTime": "2026-12-03T18:00:00+00:00/PT12H", "value": 25.4},
            {"validTime": "2026-12-06T00:00:00+00:00/P1D", "value": 50.8},
        ]}}}
        totals = nws.rain_totals(grid, now)
        self.assertAlmostEqual(totals[24], 1.5)  # 1 in + half of the 12 h block
        self.assertAlmostEqual(totals[72], 2.0)
        self.assertIsNotNone(nws.heavy_rain_alert(totals, "2026-12-03"))


class TrafficTests(unittest.TestCase):
    def event(self, id_, lat, lon, severity="MODERATE", kind="INCIDENT", road="US-101", headline="Crash"):
        return {"id": id_, "severity": severity, "event_type": kind, "headline": headline,
                "roads": [{"name": road}], "geography": {"type": "Point", "coordinates": [lon, lat]}}

    def test_filters_by_distance_route_and_severity(self):
        data = {"events": [
            self.event("near", 37.13, -121.65),
            self.event("far-101", 37.33, -121.89, road="US-101"),  # San Jose, ~19 mi
            self.event("minor", 37.13, -121.65, severity="MINOR"),
            self.event("work", 37.13, -121.65, kind="CONSTRUCTION", headline="Lane work"),
            self.event("closed", 37.14, -121.66, kind="CONSTRUCTION", headline="Road closed"),
            self.event("gilroy-152", 37.0, -121.57, road="SR-152"),  # ~10 mi, on route
        ]}
        keys = [a.key for a in traffic.parse_alerts(data)]
        self.assertEqual(sorted(keys), ["511:closed", "511:gilroy-152", "511:near"])


class PowerTests(unittest.TestCase):
    def test_describe_and_stable_key(self):
        attrs = {"OBJECTID": 5, "OutageID": "123", "ImpactedCustomers": 240, "Cause": "Weather"}
        self.assertEqual(power.outage_key(attrs), "power:123")
        self.assertIn("240 customers", power.describe(attrs))
        other = {"OBJECTID": 6, "Customers": 3}
        self.assertEqual(power.outage_key(other), power.outage_key({"OBJECTID": 99, "Customers": 3}))


class CreekTests(unittest.TestCase):
    def test_rise_alert(self):
        t0 = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
        readings = {"11153500": {
            "height": [(t0, 3.0), (t0 + timedelta(hours=3), 5.5)],
            "flow": [(t0 + timedelta(hours=3), 300.0)],
        }}
        alerts = creeks.parse_alerts(readings, "2026-12-03")
        self.assertEqual(len(alerts), 1)
        self.assertIn("rose 2.5 ft", alerts[0].message)

    def test_parse_usgs_json(self):
        data = {"value": {"timeSeries": [{
            "sourceInfo": {"siteCode": [{"value": "11153500"}]},
            "variable": {"variableCode": [{"value": "00060"}]},
            "values": [{"value": [
                {"value": "12.5", "dateTime": "2026-12-03T10:00:00.000-08:00"},
                {"value": "-999999", "dateTime": "2026-12-03T10:15:00.000-08:00"},
            ]}],
        }]}}
        readings = creeks.parse_readings(data)
        self.assertEqual(readings["11153500"]["flow"][-1][1], 12.5)


class EnsoTests(unittest.TestCase):
    def test_parse(self):
        page = "<p><b>ENSO Alert System Status:</b> El Ni&ntilde;o Advisory</p><p><b>Synopsis:</b> El Niño continues to strengthen. More text.</p>"
        self.assertEqual(enso.parse_status(page), "El Niño Advisory El Niño continues to strengthen.")


class DeliveryTests(unittest.TestCase):
    def make_run(self, hour):
        now = datetime(2026, 12, 3, hour, tzinfo=PT)
        return main.Run(now, state.load("/nonexistent"), dry_run=True)

    def test_quiet_hours_hold_non_urgent(self):
        run = self.make_run(23)
        run.alerts = [Alert("a", "Wind Advisory", "m"), Alert("b", "Flood Warning", "m", urgent=True)]
        with mock.patch.object(main.notify, "send") as send:
            main.deliver(run)
        self.assertEqual(send.call_count, 1)
        self.assertEqual(run.data["held"][0]["title"], "Wind Advisory")

    def test_no_repeats_and_updates_skipped(self):
        run = self.make_run(12)
        run.alerts = [Alert("a", "T", "m")]
        with mock.patch.object(main.notify, "send") as send:
            main.deliver(run)
            run.alerts = [Alert("a", "T", "m"), Alert("a2", "T", "m", replaces=["a"])]
            main.deliver(run)
        self.assertEqual(send.call_count, 1)

    def test_digest_once_per_morning(self):
        run = self.make_run(7)
        run.info = {"rain": {24: 0.5, 72: 1.2}, "nws": [], "creeks": ["Llagas: 10 cfs"]}
        run.data["held"] = [{"title": "Wind Advisory", "message": "m"}]
        with mock.patch.object(main.enso, "fetch_status", return_value="El Niño Advisory"), \
                mock.patch.object(main.notify, "send") as send:
            main.maybe_digest(run)
            main.maybe_digest(run)
        self.assertEqual(send.call_count, 1)
        body = send.call_args.args[1]
        self.assertIn("El Niño Advisory", body)
        self.assertIn("Overnight alerts", body)
        self.assertEqual(run.data["held"], [])


RSS = b"""<?xml version="1.0"?><rss><channel>
<item><title>Flood warning issued for Llagas Creek</title><link>https://example.com/a</link>
<pubDate>Thu, 03 Dec 2026 15:00:00 GMT</pubDate></item>
<item><title>City council approves budget</title><link>https://example.com/b</link>
<pubDate>Thu, 03 Dec 2026 15:00:00 GMT</pubDate></item>
<item><title>Storm knocks out power in Morgan Hill</title><link>https://example.com/c</link>
<pubDate>Mon, 30 Nov 2026 15:00:00 GMT</pubDate></item>
</channel></rss>"""


class NewsTests(unittest.TestCase):
    def test_keyword_and_age_filter(self):
        now = datetime(2026, 12, 3, 20, tzinfo=timezone.utc)
        items = news.parse_feed(RSS, "Test") + news.parse_feed(RSS, "Other")
        alerts = news.parse_alerts(items, now)
        self.assertEqual(len(alerts), 1)  # old story and duplicate dropped
        self.assertIn("Llagas", alerts[0].title)
        self.assertEqual(alerts[0].click, "https://example.com/a")


class DashboardTests(unittest.TestCase):
    def test_writes_json(self):
        run = main.Run(datetime(2026, 12, 3, 9, tzinfo=PT), state.load("/nonexistent"), dry_run=True)
        run.alerts = [Alert("nws:1", "Flood Warning", "m", urgent=True)]
        run.info = {"rain": {24: 1.0, 72: 2.0}, "forecast": [{"name": "Tonight", "shortForecast": "Rain",
                    "temperature": 50, "temperatureUnit": "F"}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = f"{tmp}/data.json"
            dashboard.write(run, path)
            data = json.load(open(path))
        self.assertEqual(data["current"][0]["kind"], "nws")
        self.assertEqual(data["forecast"][0]["short"], "Rain")


if __name__ == "__main__":
    unittest.main()

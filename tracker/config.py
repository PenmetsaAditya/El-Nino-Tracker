"""Settings for the Morgan Hill El Niño tracker.

Values marked GUESS are starting points to tune after a few storms.
"""

import os
from zoneinfo import ZoneInfo

# Home location: Morgan Hill, CA 95037 (approximate city center).
HOME_NAME = "Morgan Hill"
HOME_LAT = 37.1305
HOME_LON = -121.6544
TIMEZONE = ZoneInfo("America/Los_Angeles")

# Secrets come from GitHub Actions secrets.
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
API_511_KEY = os.environ.get("API_511_KEY", "").strip()
NTFY_SERVER = "https://ntfy.sh"

# NWS asks every client to send an identifying User-Agent.
USER_AGENT = "el-nino-tracker (github.com/PenmetsaAditya/el-nino-tracker)"

# Traffic (511): alert on incidents this close to home...
TRAFFIC_RADIUS_MILES = 8  # GUESS
# ...or on these roads within the wider radius below.
COMMUTE_ROADS = ["101", "MONTEREY", "152", "85"]
COMMUTE_RADIUS_MILES = 15  # GUESS

# Power outages (Cal OES / PG&E): outages within this distance.
POWER_RADIUS_MILES = 5  # GUESS

# USGS creek gauges on Llagas Creek near Morgan Hill.
CREEK_GAUGES = {
    "11153500": "Llagas Creek near Morgan Hill",
    "11153470": "Llagas Creek above Chesbro Reservoir",
}
# Alert when a creek's flow passes this many cubic feet per second. GUESS.
CREEK_FLOW_ALERT_CFS = 800
# Or when the water rises this many feet within 3 hours. GUESS.
CREEK_RISE_ALERT_FT = 2.0

# Heavy rain: alert when the forecast shows this much rain in 24 hours. GUESS.
HEAVY_RAIN_24H_INCHES = 1.5

# Quiet hours: non-urgent alerts wait for the morning summary.
QUIET_START_HOUR = 22
QUIET_END_HOUR = 6
DIGEST_HOUR = 7

# A data source that fails this many runs in a row triggers one notice.
SOURCE_FAILURE_NOTICE_AFTER = 8

# Local news feeds. GUESS: the two newspaper feed addresses follow the usual
# WordPress pattern; state/state.json shows if one fails to load.
NEWS_FEEDS = {
    "Morgan Hill Times": "https://morganhilltimes.com/feed/",
    "Gilroy Dispatch": "https://gilroydispatch.com/feed/",
    "Google News": (
        "https://news.google.com/rss/search?q=%22Morgan+Hill%22+"
        "(flood+OR+storm+OR+outage+OR+closure+OR+evacuation+OR+mudslide)"
        "&hl=en-US&gl=US&ceid=US:en"
    ),
}
NEWS_KEYWORDS = [
    "flood", "storm", "el niño", "el nino", "atmospheric river", "outage",
    "power out", "pg&e", "road closure", "evacuat", "mudslide", "landslide",
    "creek", "sandbag", "downed tree", "high wind", "wind gust",
]

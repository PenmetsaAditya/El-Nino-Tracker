# El Niño Tracker (Morgan Hill, CA)

Free phone alerts for El Niño storm impacts around Morgan Hill (95037): weather warnings, heavy rain, Llagas Creek levels, traffic incidents and closures, and PG&E power outages, each with short safety advice. A daily outlook arrives at 7 AM.

It costs $0: GitHub Actions runs a check every 15 minutes and sends push notifications through [ntfy](https://ntfy.sh).

## How it works

Every 15 minutes, `.github/workflows/alerts.yml` runs `python -m tracker.main`, which:

1. Fetches each free data source (below).
2. Keeps only what is near Morgan Hill.
3. Adds safety advice from the rulebook in `tracker/advice.py`.
4. Sends anything new to your ntfy topic, and skips alerts it already sent (`state/state.json`).

Between 10 PM and 6 AM, only urgent alerts (warnings, major incidents, fast-rising creeks) ring through. Everything else waits for the 7 AM summary.

| Source | Used for | Key |
| --- | --- | --- |
| NWS api.weather.gov | Warnings, 3-day forecast, rain totals | none |
| 511 SF Bay | Traffic incidents and road closures | `API_511_KEY` secret |
| Cal OES power outage map | PG&E outages within 5 miles | none |
| USGS gauges 11153500, 11153470 | Llagas Creek flow and height | none |
| NOAA CPC | Monthly El Niño status | none |
| Morgan Hill Times, Gilroy Dispatch, Google News RSS | Storm-related local headlines | none |

## Setup

Add two repository secrets (Settings > Secrets and variables > Actions):

- `NTFY_TOPIC`: your ntfy topic name. Use a long, random name; anyone who knows it can read your alerts.
- `API_511_KEY`: your free key from https://511.org/open-data/token

Then go to Actions > El Niño alerts > Run workflow to send a test notification.

## Dashboard

Each run writes `docs/data.json`, and `docs/index.html` shows it: active alerts, rain and 3-day forecast, Llagas Creek, local news, recent alerts, and which sources are loading.

To turn it on: Settings > Pages > Build and deployment > Deploy from a branch > `main` and `/docs` > Save. It then lives at https://penmetsaaditya.github.io/el-nino-tracker/

## Tuning

All thresholds are in `tracker/config.py`. Values marked GUESS (distances, creek flow, rain amount) should be tuned after a few storms. `state/state.json` records whether each source loaded and its last error.

## Tests

```
python -m unittest discover -s tests -t .
```

Not a replacement for official alerts: sign up for [AlertSCC](https://morganhill.ca.gov/894/Emergency-Alerting) and [Valley Water flood alerts](https://valleywater.org/floodready/sign-up-for-emergency-alerts).

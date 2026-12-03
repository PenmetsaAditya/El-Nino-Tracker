"""Power outages near home from Cal OES's statewide outage map (includes PG&E).

The dataset's field names aren't documented on data.gov, so this module looks
for likely names and records the real ones in state/status.json for tuning.
"""

import hashlib
import urllib.parse

from . import config
from .advice import advice_for, format_advice
from .http import get_json
from .models import Alert

SERVICE = (
    "https://services.arcgis.com/BLN4oKB0N1YSgvY8/arcgis/rest/services/"
    "Power_Outages_(View)/FeatureServer"
)
LAYERS = (0, 1)

CUSTOMER_FIELDS = ("impactedcustomers", "customersaffected", "estcustomers",
                   "customers", "custaffected", "numcustomers")
RESTORE_FIELDS = ("estimatedrestoretime", "estrestoretime", "etor",
                  "estimatedrestoration", "restoretime")
CAUSE_FIELDS = ("cause", "outagecause", "outagetype")
ID_FIELDS = ("outageid", "incidentid", "outage_id", "incident_id", "eventid")
UTILITY_FIELDS = ("utility", "utilityname", "company")


def fetch_outages():
    """Return (features, field names seen) for outages near home."""
    features, fields = [], set()
    errors = []
    for layer in LAYERS:
        query = urllib.parse.urlencode({
            "where": "1=1",
            "geometry": f"{config.HOME_LON},{config.HOME_LAT}",
            "geometryType": "esriGeometryPoint",
            "inSR": "4326",
            "spatialRel": "esriSpatialRelIntersects",
            "distance": str(config.POWER_RADIUS_MILES),
            "units": "esriSRUnit_StatuteMile",
            "outFields": "*",
            "returnGeometry": "false",
            "f": "json",
        })
        try:
            data = get_json(f"{SERVICE}/{layer}/query?{query}")
        except Exception as err:  # one layer failing shouldn't stop the other
            errors.append(f"layer {layer}: {err}")
            continue
        if "error" in data:
            errors.append(f"layer {layer}: {data['error']}")
            continue
        for f in data.get("features", []):
            attrs = f.get("attributes", {})
            fields.update(attrs)
            features.append(attrs)
    if errors and not features and len(errors) == len(LAYERS):
        raise RuntimeError("; ".join(errors))
    return features, sorted(fields)


def _pick(attrs, candidates):
    lowered = {k.lower(): v for k, v in attrs.items()}
    for name in candidates:
        if lowered.get(name) not in (None, ""):
            return lowered[name]
    return None


def outage_key(attrs):
    ident = _pick(attrs, ID_FIELDS)
    if ident is None:
        stable = {k: v for k, v in attrs.items() if k.lower() not in ("objectid", "fid")}
        ident = hashlib.sha1(repr(sorted(stable.items())).encode()).hexdigest()[:12]
    return f"power:{ident}"


def describe(attrs):
    customers = _pick(attrs, CUSTOMER_FIELDS)
    utility = _pick(attrs, UTILITY_FIELDS) or "PG&E"
    parts = [f"{utility} outage within {config.POWER_RADIUS_MILES} miles of {config.HOME_NAME}"]
    if customers:
        parts.append(f"{customers} customers affected")
    cause = _pick(attrs, CAUSE_FIELDS)
    if cause:
        parts.append(f"cause: {cause}")
    restore = _pick(attrs, RESTORE_FIELDS)
    if restore:
        parts.append(f"estimated restore: {restore}")
    return ", ".join(parts) + "."


def parse_alerts(features):
    alerts = []
    seen = set()
    for attrs in features:
        key = outage_key(attrs)
        if key in seen:
            continue
        seen.add(key)
        alerts.append(Alert(
            key=key,
            title="Power outage near you",
            message=describe(attrs) + format_advice(advice_for("power outage")),
            tags=["electric_plug"],
            click="https://pgealerts.alerts.pge.com/outage-tools/outage-map/",
        ))
    return alerts

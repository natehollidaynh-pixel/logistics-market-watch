"""
NOAA/NWS Weather Alerts — FREE, LIVE

Fetches active weather alerts from api.weather.gov for major freight corridors.
No API key needed. Requires a descriptive User-Agent header per NWS policy.
"""

import urllib.request
import urllib.error
import json

NWS_BASE = "https://api.weather.gov"
HEADERS = {"User-Agent": "LogisticsMarketWatch/1.0 (personal freight study tool)"}

FREIGHT_ZONES = {
    "southeast": ["GA", "FL", "SC", "NC", "AL", "TN", "MS"],
    "midwest": ["IL", "IN", "OH", "MI", "WI", "MN", "IA", "MO"],
    "northeast": ["NY", "NJ", "PA", "MA", "CT", "MD", "VA"],
    "west": ["CA", "WA", "OR", "NV", "AZ", "CO", "UT"],
    "southwest": ["TX", "OK", "AR", "LA", "NM"],
}


def get_alerts(regions=None):
    """Fetch active weather alerts for freight corridor states."""
    if regions is None:
        regions = list(FREIGHT_ZONES.keys())

    states = set()
    for r in regions:
        states.update(FREIGHT_ZONES.get(r.lower(), []))

    if not states:
        return {"alerts": [], "source": "NOAA/NWS", "live": False}

    alerts = []
    for state in sorted(states):
        try:
            url = f"{NWS_BASE}/alerts/active?area={state}&severity=Extreme,Severe"
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode())
                for feat in data.get("features", [])[:3]:
                    props = feat.get("properties", {})
                    alerts.append({
                        "state": state,
                        "event": props.get("event", "Unknown"),
                        "headline": props.get("headline", ""),
                        "severity": props.get("severity", ""),
                        "areas": props.get("areaDesc", ""),
                    })
        except Exception:
            pass

    return {
        "alerts": alerts[:15],
        "source": "NOAA/NWS api.weather.gov",
        "live": True,
        "states_checked": sorted(states),
    }

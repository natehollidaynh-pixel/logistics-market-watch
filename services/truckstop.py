"""
Truckstop.com Rate Intelligence — STUB

Truckstop provides load board data and rate analytics. Their API offers:
- Posted rate averages by lane and equipment
- Load volume and availability
- Rate trends (7/30/90 day)
- Carrier availability scoring

To activate:
1. Apply at https://truckstop.com/integrations/
2. Get OAuth2 credentials
3. Set env vars: TRUCKSTOP_CLIENT_ID, TRUCKSTOP_CLIENT_SECRET
4. Auth endpoint: https://api.truckstop.com/oauth/token

Pricing: Varies by tier, typically $300–1,500/mo.
"""

import os

TRUCKSTOP_API_BASE = "https://api.truckstop.com/rates/v1"


def is_configured():
    return bool(os.environ.get("TRUCKSTOP_CLIENT_ID") and os.environ.get("TRUCKSTOP_CLIENT_SECRET"))


def get_rates(origin_city, origin_state, dest_city, dest_state, equipment="Van"):
    """
    Fetch rate data from Truckstop.

    Equipment types: Van, Reefer, Flatbed
    When live: GET /lane-rates with query params for origin/dest/equipment

    Response includes:
    - avg_rate_per_mile
    - median_rate_per_mile
    - rate_trend_7d (percentage)
    - rate_trend_30d
    - load_count (loads posted in period)
    """
    if is_configured():
        raise NotImplementedError("Wire up Truckstop OAuth2 and GET /lane-rates")

    seed = sum(ord(c) for c in f"{origin_city}{dest_city}")
    eq_mult = {"Van": 1.0, "Reefer": 1.35, "Flatbed": 1.15}.get(equipment, 1.0)
    base = 2.15 + (seed % 110) / 100
    avg = round(base * eq_mult, 2)
    trend_7d = round((seed % 100 - 50) / 10, 1)
    trend_30d = round((seed % 80 - 40) / 8, 1)

    return {
        "source": "Truckstop (stub — set TRUCKSTOP_CLIENT_ID for live data)",
        "live": False,
        "avg_rate_per_mile": avg,
        "median_rate_per_mile": round(avg * 0.98, 2),
        "rate_trend_7d": trend_7d,
        "rate_trend_30d": trend_30d,
        "load_count": 200 + seed % 600,
        "equipment": equipment,
    }


def get_load_availability(origin_city, origin_state, radius_miles=50, equipment="Van"):
    """
    Check loads available near an origin.

    When live: GET /loads with origin coordinates and radius.
    """
    if is_configured():
        raise NotImplementedError("Wire up Truckstop GET /loads")

    seed = sum(ord(c) for c in f"{origin_city}{origin_state}")
    return {
        "source": "Truckstop (stub)",
        "live": False,
        "loads_available": 50 + seed % 200,
        "radius_miles": radius_miles,
        "equipment": equipment,
        "avg_age_hours": 4 + seed % 20,
    }

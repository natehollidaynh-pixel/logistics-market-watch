"""
Market Rate Averages — STUB

Aggregated rate data from public market sources. Provides rate trends and
load volume data for a fuller picture of market conditions.

Currently generates sample data based on lane characteristics.
"""

import os


def is_configured():
    return bool(os.environ.get("MARKET_RATE_CLIENT_ID") and os.environ.get("MARKET_RATE_CLIENT_SECRET"))


def get_rates(origin_city, origin_state, dest_city, dest_state, equipment="Van"):
    """
    Fetch market average rate data.

    Equipment types: Van, Reefer, Flatbed
    """
    if is_configured():
        raise NotImplementedError("Configure paid market rate provider")

    seed = sum(ord(c) for c in f"{origin_city}{dest_city}")
    eq_mult = {"Van": 1.0, "Reefer": 1.35, "Flatbed": 1.15}.get(equipment, 1.0)
    base = 2.15 + (seed % 110) / 100
    avg = round(base * eq_mult, 2)
    trend_7d = round((seed % 100 - 50) / 10, 1)
    trend_30d = round((seed % 80 - 40) / 8, 1)

    return {
        "source": "Market Average (sample data)",
        "live": False,
        "avg_rate_per_mile": avg,
        "median_rate_per_mile": round(avg * 0.98, 2),
        "rate_trend_7d": trend_7d,
        "rate_trend_30d": trend_30d,
        "load_count": 200 + seed % 600,
        "equipment": equipment,
    }


def get_load_availability(origin_city, origin_state, radius_miles=50, equipment="Van"):
    """Check loads available near an origin."""
    if is_configured():
        raise NotImplementedError("Configure paid market rate provider")

    seed = sum(ord(c) for c in f"{origin_city}{origin_state}")
    return {
        "source": "Load Availability (sample data)",
        "live": False,
        "loads_available": 50 + seed % 200,
        "radius_miles": radius_miles,
        "equipment": equipment,
        "avg_age_hours": 4 + seed % 20,
    }

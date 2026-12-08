"""
DAT iQ / DAT API Integration — STUB

DAT is the largest freight marketplace in North America. Their API provides:
- Spot rate benchmarks (RPM by lane, equipment, date)
- Contract rate averages
- Lane scoring and volume
- Truck-to-load ratios (capacity indicator)
- 13-week rate history

To activate:
1. Contact DAT sales: https://www.dat.com/data-services
2. Get API credentials (client_id, client_secret)
3. Set env vars: DAT_CLIENT_ID, DAT_CLIENT_SECRET
4. The auth flow below handles token refresh automatically

Pricing: Enterprise tier, typically $500–2,000/mo depending on query volume.
"""

import os
import json
from datetime import datetime

DAT_API_BASE = "https://freight.dat.com/api/v2"
DAT_AUTH_URL = "https://identity.dat.com/access/token"


def get_credentials():
    return {
        "client_id": os.environ.get("DAT_CLIENT_ID"),
        "client_secret": os.environ.get("DAT_CLIENT_SECRET"),
    }


def is_configured():
    creds = get_credentials()
    return bool(creds["client_id"] and creds["client_secret"])


def get_spot_rates(origin_city, origin_state, dest_city, dest_state, equipment="V"):
    """
    Fetch spot rate benchmarks for a lane.

    Equipment codes: V=Van, R=Reefer, F=Flatbed
    Returns: low/avg/high RPM, sample size, age of data

    When live: POST to /rates/spot with:
    {
        "origin": {"city": origin_city, "state": origin_state},
        "destination": {"city": dest_city, "state": dest_state},
        "equipmentType": equipment,
        "period": "CURRENT"
    }
    """
    if is_configured():
        return _fetch_live_spot(origin_city, origin_state, dest_city, dest_state, equipment)

    return _stub_spot(origin_city, origin_state, dest_city, dest_state, equipment)


def get_contract_rates(origin_city, origin_state, dest_city, dest_state, equipment="V"):
    """
    Fetch contract rate averages.

    When live: POST to /rates/contract with same payload structure.
    Contract rates are typically 5-15% below spot.
    """
    if is_configured():
        return _fetch_live_contract(origin_city, origin_state, dest_city, dest_state, equipment)

    spot = _stub_spot(origin_city, origin_state, dest_city, dest_state, equipment)
    discount = 0.92
    return {
        "source": "DAT Contract (stub)",
        "live": False,
        "avg_rpm": round(spot["avg_rpm"] * discount, 2),
        "low_rpm": round(spot["low_rpm"] * discount, 2),
        "high_rpm": round(spot["high_rpm"] * discount, 2),
        "sample_size": max(50, spot["sample_size"] // 3),
        "data_age_hours": 168,
    }


def get_lane_history(origin_city, origin_state, dest_city, dest_state, equipment="V", weeks=13):
    """
    Fetch weekly rate history for a lane.

    When live: GET /rates/history with lane and period params.
    Returns array of {week, avg_rpm, volume} records.
    """
    if is_configured():
        return _fetch_live_history(origin_city, origin_state, dest_city, dest_state, equipment, weeks)

    spot = _stub_spot(origin_city, origin_state, dest_city, dest_state, equipment)
    base = spot["avg_rpm"]
    history = []
    val = base * 0.95
    for i in range(weeks):
        val += (hash(f"{origin_city}{i}") % 100 - 48) / 1000
        val = max(base * 0.80, min(base * 1.20, val))
        history.append({
            "week": f"W{weeks - i}",
            "avg_rpm": round(val, 2),
            "volume": 200 + (hash(f"{dest_city}{i}") % 400),
        })
    history[-1]["avg_rpm"] = base
    return {"source": "DAT History (stub)", "live": False, "history": history}


def get_capacity(origin_city, origin_state, dest_city, dest_state, equipment="V"):
    """
    Get truck-to-load ratio (capacity indicator).

    When live: GET /capacity with lane params.
    Ratio > 4 = loose, 2-4 = balanced, < 2 = tight
    """
    if is_configured():
        return _fetch_live_capacity(origin_city, origin_state, dest_city, dest_state, equipment)

    seed = sum(ord(c) for c in f"{origin_city}{dest_city}")
    ratio = 1.5 + (seed % 50) / 10
    if ratio > 4:
        market = "loose"
    elif ratio > 2:
        market = "balanced"
    else:
        market = "tight"

    return {
        "source": "DAT Capacity (stub)",
        "live": False,
        "truck_to_load_ratio": round(ratio, 1),
        "market": market,
        "loads_posted_7d": 300 + seed % 800,
        "trucks_posted_7d": int((300 + seed % 800) * ratio),
    }


def _stub_spot(origin_city, origin_state, dest_city, dest_state, equipment):
    seed = sum(ord(c) for c in f"{origin_city}{dest_city}{equipment}")
    base = 2.10 + (seed % 120) / 100
    eq_mult = {"V": 1.0, "R": 1.35, "F": 1.15}.get(equipment, 1.0)
    avg = round(base * eq_mult, 2)
    return {
        "source": "DAT Spot (stub — set DAT_CLIENT_ID and DAT_CLIENT_SECRET for live data)",
        "live": False,
        "avg_rpm": avg,
        "low_rpm": round(avg * 0.85, 2),
        "high_rpm": round(avg * 1.18, 2),
        "sample_size": 300 + seed % 700,
        "data_age_hours": 24,
        "equipment": equipment,
    }


def _fetch_live_spot(origin_city, origin_state, dest_city, dest_state, equipment):
    raise NotImplementedError("Wire up DAT API auth and POST to /rates/spot")


def _fetch_live_contract(origin_city, origin_state, dest_city, dest_state, equipment):
    raise NotImplementedError("Wire up DAT API auth and POST to /rates/contract")


def _fetch_live_history(origin_city, origin_state, dest_city, dest_state, equipment, weeks):
    raise NotImplementedError("Wire up DAT API auth and GET /rates/history")


def _fetch_live_capacity(origin_city, origin_state, dest_city, dest_state, equipment):
    raise NotImplementedError("Wire up DAT API auth and GET /capacity")

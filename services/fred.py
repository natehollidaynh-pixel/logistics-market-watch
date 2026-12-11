"""
FRED (Federal Reserve Economic Data) — FREE, LIVE

Free API for economic indicators relevant to freight markets:
- DCOILWTICO: WTI Crude Oil Spot Price (daily)
- DCOILBRENTEU: Brent Crude Oil Spot Price (daily)
- DHOILNYH: No. 2 Heating Oil / ULSD futures (daily)
- INDPRO: Industrial Production Index (monthly, freight demand proxy)
- PCU484121484121: PPI General Freight Trucking, Long-Distance TL (monthly)
- TRFVOLUSM227NFWA: Freight Transportation Services Index (monthly)

Free key: https://fred.stlouisfed.org/docs/api/api_key.html
"""

import urllib.request
import urllib.error
import json
import os
from datetime import datetime, timedelta

FRED_BASE = "https://api.stlouisfed.org/fred/series/observations"
CACHE = {}
CACHE_TTL = timedelta(hours=1)

FREIGHT_SERIES = {
    "wti": {
        "id": "DCOILWTICO",
        "label": "WTI Crude Oil",
        "unit": "$/barrel",
        "frequency": "daily",
    },
    "brent": {
        "id": "DCOILBRENTEU",
        "label": "Brent Crude Oil",
        "unit": "$/barrel",
        "frequency": "daily",
    },
    "ulsd": {
        "id": "DHOILNYH",
        "label": "ULSD Futures (NY Harbor)",
        "unit": "$/gallon",
        "frequency": "daily",
    },
    "industrial_production": {
        "id": "INDPRO",
        "label": "Industrial Production Index",
        "unit": "index",
        "frequency": "monthly",
    },
    "ppi_trucking": {
        "id": "PCU484121484121",
        "label": "PPI: General Freight Trucking (LTL)",
        "unit": "index",
        "frequency": "monthly",
    },
    "freight_tsi": {
        "id": "TSIFRGHT",
        "label": "Freight Transportation Services Index",
        "unit": "index",
        "frequency": "monthly",
    },
}


def is_configured():
    return bool(os.environ.get("FRED_API_KEY"))


def _fetch_series(series_id, limit=180):
    api_key = os.environ.get("FRED_API_KEY")
    if not api_key:
        return None

    cache_key = f"{series_id}_{limit}"
    if cache_key in CACHE:
        cached = CACHE[cache_key]
        if (datetime.now() - cached["fetched_at"]) < CACHE_TTL:
            return cached["data"]

    url = (
        f"{FRED_BASE}?series_id={series_id}"
        f"&api_key={api_key}"
        f"&file_type=json"
        f"&sort_order=desc"
        f"&limit={limit}"
    )

    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            observations = data.get("observations", [])
            points = []
            for obs in reversed(observations):
                val = obs.get("value", ".")
                if val == ".":
                    continue
                points.append({
                    "time": obs["date"],
                    "value": float(val),
                })
            CACHE[cache_key] = {"data": points, "fetched_at": datetime.now()}
            return points
    except (urllib.error.URLError, json.JSONDecodeError, KeyError, ValueError):
        return None


def get_crude_prices():
    """Fetch WTI and Brent crude oil prices with history."""
    wti_pts = _fetch_series("DCOILWTICO", 180)
    brent_pts = _fetch_series("DCOILBRENTEU", 180)
    ulsd_pts = _fetch_series("DHOILNYH", 180)

    result = {"live": False, "source": "FRED API"}

    if wti_pts and len(wti_pts) >= 2:
        result["live"] = True
        result["wti"] = {
            "price": wti_pts[-1]["value"],
            "prev": wti_pts[-2]["value"],
            "change": round(wti_pts[-1]["value"] - wti_pts[-2]["value"], 4),
            "pct": round(((wti_pts[-1]["value"] - wti_pts[-2]["value"]) / wti_pts[-2]["value"]) * 100, 2),
            "history": wti_pts,
        }

    if brent_pts and len(brent_pts) >= 2:
        result["brent"] = {
            "price": brent_pts[-1]["value"],
            "prev": brent_pts[-2]["value"],
            "change": round(brent_pts[-1]["value"] - brent_pts[-2]["value"], 4),
            "pct": round(((brent_pts[-1]["value"] - brent_pts[-2]["value"]) / brent_pts[-2]["value"]) * 100, 2),
            "history": brent_pts,
        }

    if ulsd_pts and len(ulsd_pts) >= 2:
        result["ulsd"] = {
            "price": ulsd_pts[-1]["value"],
            "prev": ulsd_pts[-2]["value"],
            "change": round(ulsd_pts[-1]["value"] - ulsd_pts[-2]["value"], 4),
            "pct": round(((ulsd_pts[-1]["value"] - ulsd_pts[-2]["value"]) / ulsd_pts[-2]["value"]) * 100, 2),
            "history": ulsd_pts,
        }

    if result.get("wti") and result.get("ulsd"):
        ulsd_price = result["ulsd"]["price"]
        wti_gal = result["wti"]["price"] / 42
        crack = round(ulsd_price - wti_gal, 4)
        prev_crack = round(result["ulsd"]["prev"] - result["wti"]["prev"] / 42, 4)
        result["crack"] = {
            "price": crack,
            "change": round(crack - prev_crack, 4),
            "pct": round(((crack - prev_crack) / prev_crack) * 100, 2) if prev_crack else 0,
        }

    return result


def get_economic_indicators():
    """Fetch freight-relevant economic indicators."""
    indicators = {}

    indpro = _fetch_series("INDPRO", 24)
    if indpro and len(indpro) >= 2:
        latest = indpro[-1]
        prev = indpro[-2]
        indicators["industrial_production"] = {
            "value": latest["value"],
            "date": latest["time"],
            "change": round(latest["value"] - prev["value"], 2),
            "pct": round(((latest["value"] - prev["value"]) / prev["value"]) * 100, 2),
            "label": "Industrial Production Index",
            "signal": "up" if latest["value"] > prev["value"] else "down",
            "interpretation": "Rising production = more freight to move" if latest["value"] > prev["value"] else "Falling production = less freight demand",
        }

    ppi = _fetch_series("PCU484121484121", 24)
    if ppi and len(ppi) >= 2:
        latest = ppi[-1]
        prev = ppi[-2]
        indicators["ppi_trucking"] = {
            "value": latest["value"],
            "date": latest["time"],
            "change": round(latest["value"] - prev["value"], 2),
            "pct": round(((latest["value"] - prev["value"]) / prev["value"]) * 100, 2),
            "label": "PPI: General Freight Trucking",
            "signal": "up" if latest["value"] > prev["value"] else "down",
            "interpretation": "Rising PPI = carriers charging more, tighter capacity" if latest["value"] > prev["value"] else "Falling PPI = rates softening, shipper leverage",
        }

    tsi = _fetch_series("TSIFRGHT", 24)
    if tsi and len(tsi) >= 2:
        latest = tsi[-1]
        prev = tsi[-2]
        indicators["freight_tsi"] = {
            "value": latest["value"],
            "date": latest["time"],
            "change": round(latest["value"] - prev["value"], 2),
            "pct": round(((latest["value"] - prev["value"]) / prev["value"]) * 100, 2),
            "label": "Freight Transportation Services Index",
            "signal": "up" if latest["value"] > prev["value"] else "down",
            "interpretation": "Rising TSI = freight volumes increasing" if latest["value"] > prev["value"] else "Falling TSI = freight volumes decreasing",
        }

    return {
        "source": "FRED API (Federal Reserve Economic Data)",
        "live": bool(indicators),
        "indicators": indicators,
    }

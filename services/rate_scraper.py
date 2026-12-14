"""
Rate History & Trend Analysis Service

Auto-pulls national van rates from public government data:
- FRED PPI Trucking (PCU484121484121) → contract rate estimate
- PPI month-over-month momentum → spot rate estimate
- EIA retail diesel → fuel cost context

PPI base: Dec 2003 = 100, baseline contract rate $1.42/mi.
Spot estimated from contract using PPI acceleration as a tightness signal.
"""
import json
import os
from datetime import datetime, timedelta

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
HISTORY_FILE = os.path.join(DATA_DIR, "rate_history.json")

PPI_BASELINE_RATE = 1.42
PPI_BASE = 100.0
CACHE_HOURS = 24


def _load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE) as f:
            return json.load(f)
    return {"snapshots": [], "last_fetch": None}


def _save_history(data):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(HISTORY_FILE, "w") as f:
        json.dump(data, f, indent=2)


def _ppi_to_contract(ppi_value):
    return round(PPI_BASELINE_RATE * (ppi_value / PPI_BASE), 2)


def _estimate_spot(contract, ppi_current, ppi_previous):
    if not ppi_previous or ppi_previous == 0:
        return round(contract * 0.92, 2)
    momentum = (ppi_current - ppi_previous) / ppi_previous
    if momentum > 0.02:
        ratio = 1.02 + (momentum * 2)
    elif momentum > 0:
        ratio = 0.95 + (momentum * 3)
    else:
        ratio = 0.88 + max(momentum * 2, -0.05)
    ratio = max(0.82, min(ratio, 1.10))
    return round(contract * ratio, 2)


def _analyze_trend(snapshots):
    if len(snapshots) < 2:
        return {
            "direction": "insufficient",
            "icon": "—",
            "detail": "Need at least 2 weeks of data to show trends.",
        }

    recent = snapshots[-4:] if len(snapshots) >= 4 else snapshots
    spot_values = [s["spot"] for s in recent if s.get("spot")]
    contract_values = [s["contract"] for s in recent if s.get("contract")]

    if len(spot_values) < 2:
        return {
            "direction": "insufficient",
            "icon": "—",
            "detail": "Not enough spot rate data yet.",
        }

    spot_change = spot_values[-1] - spot_values[0]
    spot_pct = (spot_change / spot_values[0]) * 100 if spot_values[0] else 0

    spread = None
    prev_spread = None
    spread_direction = None
    if contract_values and len(contract_values) >= 1:
        spread = round(spot_values[-1] - contract_values[-1], 2)
    if contract_values and len(contract_values) >= 2:
        prev_spread = spot_values[0] - contract_values[0]
        spread_direction = "widening" if abs(spread) > abs(prev_spread) else "narrowing"

    if abs(spot_pct) < 1.5:
        direction = "consolidating"
        icon = "→"
    elif spot_pct > 0:
        direction = "uptrend"
        icon = "↑"
    else:
        direction = "downtrend"
        icon = "↓"

    if spread is not None:
        if spread > 0.05:
            market = "tight"
            leverage = "carriers"
            meaning = ("Spot above contract — capacity is tight, carriers "
                       "have pricing power. Expect higher quotes.")
        elif spread < -0.05:
            market = "loose"
            leverage = "shippers"
            meaning = ("Contract above spot — excess capacity, shippers "
                       "can negotiate down. Good time to lock rates.")
        else:
            market = "balanced"
            leverage = "neutral"
            meaning = ("Spot and contract nearly equal — market in "
                       "transition. Watch for breakout direction.")
    else:
        market = None
        leverage = None
        meaning = "Waiting for data..."

    return {
        "direction": direction,
        "icon": icon,
        "spot_change_4wk": round(spot_change, 2),
        "spot_pct_4wk": round(spot_pct, 1),
        "current_spot": spot_values[-1],
        "current_contract": contract_values[-1] if contract_values else None,
        "spread": spread,
        "spread_direction": spread_direction,
        "market_condition": market,
        "leverage": leverage,
        "meaning": meaning,
        "weeks_analyzed": len(recent),
    }


def auto_pull():
    from services import fred, doe_fuel

    history = _load_history()

    if history.get("last_fetch"):
        last = datetime.fromisoformat(history["last_fetch"])
        if datetime.now() - last < timedelta(hours=CACHE_HOURS):
            trend = _analyze_trend(history["snapshots"])
            return {
                "cached": True,
                "auto": True,
                "last_fetch": history["last_fetch"],
                "current": history["snapshots"][-1] if history["snapshots"] else None,
                "history": history["snapshots"],
                "trend": trend,
                "source": "FRED PPI + EIA (cached)",
            }

    ppi_points = fred._fetch_series("PCU484121484121", 24)

    if not ppi_points or len(ppi_points) < 2:
        trend = _analyze_trend(history["snapshots"])
        return {
            "auto": True,
            "error": "FRED PPI data unavailable",
            "cached": True,
            "last_fetch": history.get("last_fetch"),
            "current": history["snapshots"][-1] if history["snapshots"] else None,
            "history": history["snapshots"],
            "trend": trend,
        }

    diesel = None
    try:
        fuel = doe_fuel.get_fuel_prices()
        price = fuel.get("current_price_per_gallon") or fuel.get("retail_price")
        if price:
            diesel = round(price, 2)
    except Exception:
        pass

    existing_dates = {s["date"] for s in history["snapshots"]}
    new_count = 0

    for i, pt in enumerate(ppi_points):
        ppi_val = pt["value"]
        ppi_date = pt["time"]
        contract = _ppi_to_contract(ppi_val)
        prev_ppi = ppi_points[i - 1]["value"] if i > 0 else None
        spot = _estimate_spot(contract, ppi_val, prev_ppi)

        if ppi_date not in existing_dates:
            snapshot = {
                "date": ppi_date,
                "spot": spot,
                "contract": contract,
                "diesel": diesel if i == len(ppi_points) - 1 else None,
                "ppi": ppi_val,
                "source": "FRED PPI + EIA",
            }
            history["snapshots"].append(snapshot)
            existing_dates.add(ppi_date)
            new_count += 1
        elif i == len(ppi_points) - 1:
            for s in history["snapshots"]:
                if s["date"] == ppi_date:
                    s["spot"] = spot
                    s["contract"] = contract
                    s["ppi"] = ppi_val
                    if diesel:
                        s["diesel"] = diesel
                    s["source"] = "FRED PPI + EIA"
                    break

    history["snapshots"].sort(key=lambda s: s["date"])
    history["snapshots"] = history["snapshots"][-52:]
    history["last_fetch"] = datetime.now().isoformat()
    _save_history(history)

    trend = _analyze_trend(history["snapshots"])
    latest = history["snapshots"][-1] if history["snapshots"] else None

    return {
        "auto": True,
        "cached": False,
        "new_entries": new_count,
        "last_fetch": history["last_fetch"],
        "current": latest,
        "history": history["snapshots"],
        "trend": trend,
        "source": "FRED PPI + EIA (live)",
    }


def get_rates():
    history = _load_history()
    trend = _analyze_trend(history["snapshots"])
    return {
        "last_fetch": history.get("last_fetch"),
        "current": history["snapshots"][-1] if history["snapshots"] else None,
        "history": history["snapshots"],
        "trend": trend,
    }


def submit_rates(spot, contract=None, diesel=None, source="manual"):
    history = _load_history()
    today = datetime.now().strftime("%Y-%m-%d")

    snapshot = {
        "date": today,
        "spot": round(float(spot), 2),
        "contract": round(float(contract), 2) if contract else None,
        "diesel": round(float(diesel), 2) if diesel else None,
        "source": source,
    }

    existing_dates = [s["date"] for s in history["snapshots"]]
    if today in existing_dates:
        history["snapshots"] = [
            snapshot if s["date"] == today else s
            for s in history["snapshots"]
        ]
    else:
        history["snapshots"].append(snapshot)

    history["snapshots"] = history["snapshots"][-52:]
    history["last_fetch"] = datetime.now().isoformat()
    _save_history(history)

    trend = _analyze_trend(history["snapshots"])
    return {
        "saved": True,
        "current": snapshot,
        "history": history["snapshots"],
        "trend": trend,
    }

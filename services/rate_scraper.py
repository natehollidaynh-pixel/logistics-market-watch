"""
Rate History & Trend Analysis Service

Stores weekly spot/contract rate snapshots, calculates trends, and
provides market context. The frontend auto-populates from DAT Trendlines
(client-side rendered); FRED PPI Trucking provides a contract proxy.
"""
import json
import os
from datetime import datetime

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
HISTORY_FILE = os.path.join(DATA_DIR, "rate_history.json")


def _load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE) as f:
            return json.load(f)
    return {"snapshots": [], "last_fetch": None}


def _save_history(data):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(HISTORY_FILE, "w") as f:
        json.dump(data, f, indent=2)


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
        meaning = "Enter contract rate to see spread analysis."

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

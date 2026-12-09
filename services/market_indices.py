"""
Market Indices — STUB

National freight market indices that inform pricing strategy:
- OTRI (Outbound Tender Rejection Index): % of loads carriers reject
- OTVI (Outbound Tender Volume Index): total tender volume
- Contract load accepted volume

When a paid market data subscription is configured, this module will
fetch live indices.

Currently returns sample index values.
"""

import os


def is_configured():
    return bool(os.environ.get("MARKET_INDEX_API_KEY"))


def get_market_indices():
    """Fetch national market indices."""
    if is_configured():
        raise NotImplementedError("Configure paid market index provider")

    return {
        "source": "Market Indices (sample data)",
        "live": False,
        "indices": {
            "OTRI.USA": {
                "value": 5.82,
                "description": "Outbound Tender Rejection Index — % of loads rejected by carriers",
                "signal": "low",
                "interpretation": "Carriers accepting most loads — shipper-favorable market",
            },
            "OTVI.USA": {
                "value": 12847,
                "description": "Outbound Tender Volume Index — relative tender volume",
                "signal": "normal",
                "interpretation": "Freight demand near seasonal baseline",
            },
            "CLAV.USA": {
                "value": 118.2,
                "description": "Contract Load Accepted Volume — contracted loads moving",
                "signal": "normal",
            },
        },
        "market_summary": "National freight market is balanced with low rejection rates. Spot rates are near floor. Favorable conditions for shippers and brokers to negotiate.",
    }


def get_lane_score(origin_market, dest_market):
    """Get a lane-level market score (0-100)."""
    if is_configured():
        raise NotImplementedError("Configure paid market index provider")

    seed = sum(ord(c) for c in f"{origin_market}{dest_market}")
    score = 20 + seed % 60

    return {
        "source": "Lane Score (sample data)",
        "live": False,
        "lane_score": score,
        "origin_market": origin_market,
        "dest_market": dest_market,
        "interpretation": (
            "Very tight" if score >= 80 else
            "Tight" if score >= 60 else
            "Balanced" if score >= 40 else
            "Loose" if score >= 20 else
            "Very loose"
        ),
    }

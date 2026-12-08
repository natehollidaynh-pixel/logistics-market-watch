"""
FreightWaves SONAR — STUB

SONAR is the freight market's leading data platform. Provides macro-level
market indices that inform pricing strategy:
- OTRI (Outbound Tender Rejection Index): % of loads carriers reject — high = tight capacity
- OTVI (Outbound Tender Volume Index): total tender volume — demand signal
- Spot rate indices by region and equipment
- Intermodal and cross-border metrics

To activate:
1. Subscribe at https://www.freightwaves.com/sonar
2. Get API credentials
3. Set env vars: SONAR_API_KEY, SONAR_API_SECRET

Pricing: Enterprise, typically $1,000–5,000/mo depending on data depth.
"""

import os

SONAR_API_BASE = "https://api.sonar.freightwaves.com/v1"


def is_configured():
    return bool(os.environ.get("SONAR_API_KEY"))


def get_market_indices():
    """
    Fetch national market indices.

    When live: GET /indices with params for specific metrics.

    Key indices:
    - OTRI.USA: National outbound tender rejection index
    - OTVI.USA: National outbound tender volume index
    - DATVF.VAN: DAT Van Freight index
    - FUELS.USA: National diesel fuel index
    """
    if is_configured():
        raise NotImplementedError("Wire up SONAR GET /indices")

    return {
        "source": "SONAR (stub — set SONAR_API_KEY for live indices)",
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
    """
    Get a lane-level market score.

    When live: GET /lane-score with origin/dest market codes.
    Market codes map metros to SONAR's 135 freight markets.

    Score interpretation:
    - 80-100: Very tight, rates rising fast
    - 60-79: Tight, rates above average
    - 40-59: Balanced
    - 20-39: Loose, rates below average
    - 0-19: Very loose, rates near floor
    """
    if is_configured():
        raise NotImplementedError("Wire up SONAR GET /lane-score")

    seed = sum(ord(c) for c in f"{origin_market}{dest_market}")
    score = 20 + seed % 60

    return {
        "source": "SONAR (stub)",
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

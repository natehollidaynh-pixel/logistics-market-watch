"""
Market Indices — FRED-powered when configured, sample fallback

When FRED_API_KEY is set, fetches real economic indicators:
- Industrial Production Index (freight demand proxy)
- PPI: General Freight Trucking (rate trend signal)
- Freight Transportation Services Index (volume trend)

Without the key, returns sample data for display.
"""

import os

from services import fred


def is_configured():
    return fred.is_configured()


def get_market_indices():
    """Fetch national market indices — live from FRED or sample fallback."""
    if fred.is_configured():
        econ = fred.get_economic_indicators()
        if econ.get("live") and econ.get("indicators"):
            indices = {}
            ind = econ["indicators"]

            if "industrial_production" in ind:
                ip = ind["industrial_production"]
                indices["INDPRO"] = {
                    "value": ip["value"],
                    "date": ip["date"],
                    "description": "Industrial Production Index — proxy for freight demand",
                    "signal": ip["signal"],
                    "change_pct": ip["pct"],
                    "interpretation": ip["interpretation"],
                }

            if "ppi_trucking" in ind:
                ppi = ind["ppi_trucking"]
                indices["PPI.TRUCK"] = {
                    "value": ppi["value"],
                    "date": ppi["date"],
                    "description": "PPI: General Freight Trucking — rate trend indicator",
                    "signal": ppi["signal"],
                    "change_pct": ppi["pct"],
                    "interpretation": ppi["interpretation"],
                }

            if "freight_tsi" in ind:
                tsi = ind["freight_tsi"]
                indices["TSI.FREIGHT"] = {
                    "value": tsi["value"],
                    "date": tsi["date"],
                    "description": "Freight Transportation Services Index — volume trend",
                    "signal": tsi["signal"],
                    "change_pct": tsi["pct"],
                    "interpretation": tsi["interpretation"],
                }

            summary_parts = []
            for key, idx in indices.items():
                direction = "rising" if idx["signal"] == "up" else "falling"
                summary_parts.append(f"{idx['description'].split(' — ')[0]} is {direction} ({idx['change_pct']:+.1f}%)")

            return {
                "source": "FRED API (Federal Reserve Economic Data)",
                "live": True,
                "indices": indices,
                "market_summary": ". ".join(summary_parts) + "." if summary_parts else "Economic data loaded.",
            }

    return {
        "source": "Market Indices (sample data)",
        "live": False,
        "indices": {
            "INDPRO": {
                "value": 103.2,
                "description": "Industrial Production Index — proxy for freight demand",
                "signal": "neutral",
                "interpretation": "Production steady — freight demand near baseline",
            },
            "PPI.TRUCK": {
                "value": 118.5,
                "description": "PPI: General Freight Trucking — rate trend indicator",
                "signal": "neutral",
                "interpretation": "Trucking producer prices flat — rates stable",
            },
            "TSI.FREIGHT": {
                "value": 135.8,
                "description": "Freight Transportation Services Index — volume trend",
                "signal": "neutral",
                "interpretation": "Freight volumes near seasonal norm",
            },
        },
        "market_summary": "Sample data — set FRED_API_KEY for live economic indicators (free at fred.stlouisfed.org).",
    }


def get_lane_score(origin_market, dest_market):
    """Get a lane-level market score (0-100)."""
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

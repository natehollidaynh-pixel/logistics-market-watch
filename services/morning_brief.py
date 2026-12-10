"""
Morning Brief Generator

Assembles public market data and sends it to the Claude API for a
two-minute morning brief. Falls back to a raw data panel when the
API key is not set or the call fails.

Only public data goes to Claude: fuel prices, weather alerts, spread
entries, and market indices. No employer data of any kind.
"""

import json
import os
import urllib.request
import urllib.error


def is_configured():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def generate_brief(fuel_data, weather_alerts, spread_entry, indices, regions, equipment):
    """Generate a morning brief from public data.

    Returns {"brief_html": str, "source": str, "live": bool, "raw_data": dict}
    """
    raw = _build_raw_data(fuel_data, weather_alerts, spread_entry, indices, regions, equipment)

    if not is_configured():
        return {
            "brief_html": _format_raw_fallback(raw),
            "source": "Template (no ANTHROPIC_API_KEY set)",
            "live": False,
            "raw_data": raw,
        }

    try:
        brief_text = _call_claude(raw, regions, equipment)
        return {
            "brief_html": brief_text,
            "source": "Claude API (claude-opus-5-5)",
            "live": True,
            "raw_data": raw,
        }
    except Exception as e:
        return {
            "brief_html": _format_raw_fallback(raw) + f"\n<p style='color:var(--red);font-size:11px;'>Brief unavailable: {str(e)[:120]}</p>",
            "source": f"Fallback (API error)",
            "live": False,
            "raw_data": raw,
        }


def _build_raw_data(fuel_data, weather_alerts, spread_entry, indices, regions, equipment):
    raw = {}
    if fuel_data:
        raw["fuel"] = {
            "diesel_price": fuel_data.get("current_price_per_gallon"),
            "source": fuel_data.get("source", "EIA"),
        }
    if weather_alerts:
        raw["weather"] = weather_alerts.get("alerts", [])[:10]
    if spread_entry:
        raw["spread"] = spread_entry
    if indices:
        raw["indices"] = {k: v.get("value") for k, v in indices.get("indices", {}).items()}
    raw["regions"] = regions
    raw["equipment"] = equipment
    return raw


def _call_claude(raw_data, regions, equipment):
    api_key = os.environ["ANTHROPIC_API_KEY"]
    region_str = ", ".join(regions) if regions else "National"
    equip_str = ", ".join(equipment) if equipment else "Van"

    prompt = f"""You are a freight market analyst writing a two-minute morning brief for a broker sales rep.
Use ONLY the data provided below. Do not invent numbers or cite sources not shown.

DATA:
{json.dumps(raw_data, indent=2)}

FOCUS: Regions: {region_str}. Equipment: {equip_str}.

Write exactly these five sections, each 1-3 sentences:
1. One-line fuel outlook
2. What moved, and why
3. Spread status and which pitch fits this week
4. Weather or disruption risks by region
5. Three talking points for today's calls

Keep it conversational, direct, and actionable. No headers beyond the numbers.
No employer names, customer names, or proprietary data."""

    body = json.dumps({
        "model": "claude-opus-5-5",
        "max_tokens": 1024,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read().decode())

    if result.get("stop_reason") != "end_turn":
        raise RuntimeError(f"Unexpected stop_reason: {result.get('stop_reason')}")

    text = ""
    for block in result.get("content", []):
        if block.get("type") == "text":
            text += block["text"]

    return text.replace("\n", "<br>")


def _format_raw_fallback(raw):
    lines = ["<strong>Raw Market Data</strong> (set ANTHROPIC_API_KEY for AI brief)<br><br>"]
    fuel = raw.get("fuel", {})
    if fuel.get("diesel_price"):
        lines.append(f"Diesel: <strong>${fuel['diesel_price']:.2f}/gal</strong> ({fuel.get('source', 'EIA')})<br>")
    alerts = raw.get("weather", [])
    if alerts:
        lines.append(f"<br><strong>Weather Alerts ({len(alerts)}):</strong><br>")
        for a in alerts[:5]:
            lines.append(f"• {a.get('state', '?')}: {a.get('event', 'Alert')} — {a.get('headline', '')[:100]}<br>")
    spread = raw.get("spread")
    if spread:
        lines.append(f"<br>Latest spread entry: Spot ${spread.get('spot', '?')}/mi, Contract ${spread.get('contract', '?')}/mi<br>")
    indices = raw.get("indices", {})
    if indices:
        lines.append("<br><strong>Market Indices:</strong><br>")
        for k, v in indices.items():
            lines.append(f"• {k}: {v}<br>")
    return "".join(lines)

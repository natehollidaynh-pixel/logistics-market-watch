"""
Morning Brief Generator

Assembles public market data and sends it to the Claude API for an
educational morning brief. Falls back to a structured data panel with
context explanations when the API key is not set or the call fails.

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
            "brief_html": _format_raw_fallback(raw) + f"\n<p style='color:var(--red);font-size:11px;'>AI brief unavailable: {str(e)[:120]}</p>",
            "source": f"Fallback (API error)",
            "live": False,
            "raw_data": raw,
        }


def _build_raw_data(fuel_data, weather_alerts, spread_entry, indices, regions, equipment):
    raw = {}
    if fuel_data:
        raw["fuel"] = {
            "diesel_price": fuel_data.get("current_price_per_gallon"),
            "fsc_per_mile": fuel_data.get("fsc_per_mile"),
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

    prompt = f"""You are a freight market coach writing a morning brief for a NEW broker sales rep
who is still learning the industry. This is a LEARNING TOOL — your job is to explain
what the numbers mean, why they matter, and exactly how they affect what this rep
should do today, this week, and this month.

Use ONLY the data provided below. Do not invent numbers or cite sources not shown.

DATA:
{json.dumps(raw_data, indent=2)}

FOCUS: Regions: {region_str}. Equipment: {equip_str}.

Format as HTML sections using <div> tags with inline styles. Use this exact structure:

<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--accent);">
    Fuel: What It Means for Your Calls
  </div>
  <div style="font-size:12px;line-height:1.7;">
    State the diesel price. Then explain: how does the FSC formula work (price minus
    $1.25 base, divided by 6 MPG)? What does this FSC mean per mile and per 1000-mile
    load? Is fuel trending up or stable? How should the rep talk about fuel surcharges
    with shippers — what question should they ask, what should they listen for?
  </div>
</div>

<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--accent);">
    Spot vs. Contract: Reading the Spread
  </div>
  <div style="font-size:12px;line-height:1.7;">
    If spread data is available, explain: what does the gap between spot and contract
    tell us? When spot is below contract, what does that mean for the market and for
    how the rep pitches? When spot is above contract? Teach the rep what "tight" vs
    "loose" means in practice — how it changes carrier behavior, shipper leverage, and
    what the rep should pitch (contract lock-in vs spot savings).
  </div>
</div>

<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--accent);">
    Weather & Disruption Risks
  </div>
  <div style="font-size:12px;line-height:1.7;">
    If weather alerts exist, explain which freight corridors they affect and why
    weather matters for freight (delays push spot rates up, capacity tightens in
    affected regions, shippers may need backup carriers). If no alerts, say so and
    explain what to watch for seasonally. Connect it to the rep's regions.
  </div>
</div>

<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--accent);">
    What This Means for Your Day
  </div>
  <div style="font-size:12px;line-height:1.7;">
    Give 3-4 specific, practical actions. Not generic "make calls" — tie each one
    to the data above. Example: "Diesel is flat, so fuel surcharges aren't a pain
    point today. Lead with capacity instead — ask shippers if they've had any
    tender rejections lately." Teach the rep what to say and what to listen for.
  </div>
</div>

<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--text-tertiary);">
    Vocabulary Builder
  </div>
  <div style="font-size:11px;line-height:1.7;color:var(--text-secondary);">
    Pick 2-3 terms from today's data the rep should know cold. Define each in one
    sentence, then give a one-sentence example of how to use it on a call.
  </div>
</div>

Keep it conversational and direct. Write like a mentor, not a textbook.
No employer names, customer names, or proprietary data."""

    body = json.dumps({
        "model": "claude-opus-5-5",
        "max_tokens": 2048,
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

    with urllib.request.urlopen(req, timeout=45) as resp:
        result = json.loads(resp.read().decode())

    if result.get("stop_reason") != "end_turn":
        raise RuntimeError(f"Unexpected stop_reason: {result.get('stop_reason')}")

    text = ""
    for block in result.get("content", []):
        if block.get("type") == "text":
            text += block["text"]

    return text


def _format_raw_fallback(raw):
    sections = []

    # Fuel section
    fuel = raw.get("fuel", {})
    diesel = fuel.get("diesel_price")
    fsc = fuel.get("fsc_per_mile")
    if diesel:
        fsc_str = f"${fsc:.3f}" if fsc else "N/A"
        fsc_per_1000 = f"${fsc * 1000:.0f}" if fsc else "N/A"
        sections.append(f"""<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--accent);">Fuel: What It Means for Your Calls</div>
  <div style="font-size:12px;line-height:1.7;">
    National diesel is <strong>${diesel:.2f}/gal</strong> ({fuel.get('source', 'EIA')}).
    That puts the fuel surcharge at <strong>{fsc_str}/mi</strong> — on a 1,000-mile load, that's <strong>{fsc_per_1000}</strong> in fuel alone on top of the linehaul rate.<br><br>
    <strong>Why it matters:</strong> The fuel surcharge (FSC) is calculated as (diesel price − $1.25 base) ÷ 6 MPG. When diesel rises, FSC rises automatically on most contracts. Shippers feel this.
    On calls today, if fuel is stable, don't lead with it — it's not a pain point. If it's rising, use it: <em>"Fuel is up — have you locked in your surcharge terms for next quarter?"</em>
  </div>
</div>""")

    # Spread section
    spread = raw.get("spread")
    if spread:
        spot = spread.get("spot", 0)
        contract = spread.get("contract", 0)
        diff = spot - contract
        direction = "above" if diff > 0 else "below"
        market = "tight (carrier-favored)" if diff > 0 else "loose (shipper-favored)"
        sections.append(f"""<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--accent);">Spot vs. Contract: Reading the Spread</div>
  <div style="font-size:12px;line-height:1.7;">
    Your latest entry: Spot <strong>${spot:.2f}/mi</strong>, Contract <strong>${contract:.2f}/mi</strong>. Spot is <strong>${abs(diff):.2f} {direction}</strong> contract.<br><br>
    <strong>What this means:</strong> {'When spot exceeds contract, carriers reject contracted loads to chase higher spot rates. The market is tight. Shippers who relied on contract rates are getting burned. Your pitch: <em>"Are your carriers actually covering, or are you seeing rejections? I can backfill the gaps."</em>' if diff > 0 else 'When spot is below contract, carriers need loads and will accept lower rates. Shippers have leverage. Your pitch: <em>"The spot market is soft right now — if you are locked into high contract rates, I can show you what the open market actually looks like."</em>'}<br><br>
    <strong>Market read:</strong> {market}. {'Book loads 48+ hours ahead if possible — last-minute will cost more.' if diff > 0 else 'Negotiate aggressively — carriers will compete for your freight.'}
  </div>
</div>""")
    else:
        sections.append("""<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--accent);">Spot vs. Contract: Reading the Spread</div>
  <div style="font-size:12px;line-height:1.7;">
    No spread data yet. Go to the <strong>Spread</strong> tab and enter this week's spot and contract rates from public sources.
    The spread between spot and contract is the single most important market signal — it tells you whether carriers or shippers have leverage, and it changes your entire pitch.
  </div>
</div>""")

    # Weather section
    alerts = raw.get("weather", [])
    if alerts:
        alert_lines = "".join(
            f"<li><strong>{a.get('state', '?')}</strong>: {a.get('event', 'Alert')} — {a.get('headline', '')[:120]}</li>"
            for a in alerts[:5]
        )
        sections.append(f"""<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--accent);">Weather & Disruption Risks</div>
  <div style="font-size:12px;line-height:1.7;">
    <strong>{len(alerts)} active alert(s)</strong> in your regions:<br>
    <ul style="padding-left:16px;margin:6px 0;">{alert_lines}</ul>
    <strong>Why weather matters for freight:</strong> Severe weather delays pickups and deliveries, reduces available trucks in the area, and pushes spot rates up in affected corridors.
    If a shipper's lanes run through these states, mention it: <em>"There's severe weather in [state] this week — capacity is going to tighten. Want me to monitor your lanes?"</em>
  </div>
</div>""")
    else:
        region_str = ", ".join(r.capitalize() for r in raw.get("regions", [])) or "your regions"
        sections.append(f"""<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--accent);">Weather & Disruption Risks</div>
  <div style="font-size:12px;line-height:1.7;">
    No severe weather alerts in {region_str} right now. Clear lanes mean steady capacity — no disruption premium to worry about today.
    <strong>Seasonal watch:</strong> Winter storms (Nov-Mar) and hurricane season (Jun-Nov) are the big freight disruptors. Produce season (Apr-Jun) tightens reefer capacity in the Southeast and West.
  </div>
</div>""")

    # Action items
    actions = ["<li>Review the Spread tab — are your numbers current this week?</li>"]
    if diesel and fsc:
        actions.append(f"<li>Diesel is ${diesel:.2f}/gal (FSC {f'${fsc:.3f}' if fsc else 'N/A'}/mi) — {'lead with fuel savings if it dropped' if diesel < 3.80 else 'mention surcharge stability if asked about pricing'}.</li>")
    if spread:
        if diff > 0:
            actions.append("<li>Tight market: ask prospects about tender rejections. That's your opening.</li>")
        else:
            actions.append("<li>Loose market: pitch spot savings to shippers locked into high contracts.</li>")
    actions.append("<li>Check the Margin Calc before quoting — know your numbers before the call, not during.</li>")

    sections.append(f"""<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--accent);">What This Means for Your Day</div>
  <div style="font-size:12px;line-height:1.7;">
    <ul style="padding-left:16px;margin:4px 0;line-height:1.9;">{''.join(actions)}</ul>
  </div>
</div>""")

    # Vocabulary builder
    sections.append("""<div style="margin-bottom:18px;">
  <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:var(--text-tertiary);">Vocabulary Builder</div>
  <div style="font-size:11px;line-height:1.7;color:var(--text-secondary);">
    <strong>FSC (Fuel Surcharge):</strong> The per-mile fee that adjusts for diesel costs, recalculated weekly from the DOE national average. On a call: <em>"Our FSC is pegged to the DOE index — completely transparent."</em><br>
    <strong>Tender Rejection:</strong> When a carrier refuses a contracted load, usually to chase higher spot rates. On a call: <em>"If your carriers are rejecting tenders, that means the spot market is paying more than your contract — I can help fill those gaps."</em><br>
    <strong>Spread:</strong> The gap between spot and contract rates. When spread is positive (spot &gt; contract), the market is tight. On a call: <em>"The spot-contract spread is widening — shippers who don't have backup capacity are paying a premium."</em>
  </div>
</div>""")

    footer = """<div style="font-size:10px;color:var(--text-tertiary);border-top:1px solid var(--border);padding-top:8px;">
  Set ANTHROPIC_API_KEY for an AI-generated brief personalized to your regions and equipment. Data from public sources only.
</div>"""

    return "\n".join(sections) + footer

#!/usr/bin/env python3
"""
Logistics Market Watch — API Server

Serves the frontend and provides API endpoints that aggregate data from
public freight market sources.

Usage:
    python3 server.py                    # starts on port 8080
    EIA_API_KEY=xxx python3 server.py    # with live DOE fuel data

Environment variables for live data:
    EIA_API_KEY          — Free: https://www.eia.gov/opendata/register.php
    FMCSA_API_KEY        — Free: https://mobile.fmcsa.dot.gov/QCDevsite/
"""

import http.server
import json
import os
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# Load .env file if present
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, val = line.partition("=")
                key, val = key.strip(), val.strip()
                if val and key not in os.environ:
                    os.environ[key] = val

from services import doe_fuel, spot_rates, market_rates, rate_prediction, market_indices, fmcsa, routes
from services import weather, morning_brief, fred, rate_scraper

PORT = int(os.environ.get("PORT", 8080))
STATIC_DIR = Path(__file__).parent


def parse_location(loc_string):
    """Parse 'City, ST' or 'City ST' into (city, state)."""
    loc = loc_string.strip()
    if "," in loc:
        parts = [p.strip() for p in loc.split(",")]
        return parts[0], parts[1] if len(parts) > 1 else ""
    parts = loc.rsplit(" ", 1)
    return parts[0], parts[1] if len(parts) > 1 else ""


EQUIPMENT_MAP = {
    "dry-van": {"spot": "V", "market": "Van", "predict": "V", "label": "Dry Van"},
    "reefer": {"spot": "R", "market": "Reefer", "predict": "R", "label": "Reefer"},
    "flatbed": {"spot": "F", "market": "Flatbed", "predict": "F", "label": "Flatbed"},
    "ltl": {"spot": "V", "market": "Van", "predict": "V", "label": "LTL"},
}


class LMWHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/"):
            params = dict(urllib.parse.parse_qsl(parsed.query))
            self._handle_api(path, params)
        else:
            if path == "/":
                self.path = "/index.html"
            super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/brief":
            try:
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length)) if length else {}
                result = self._generate_morning_brief(body)
                self._json_response(200, result)
            except Exception as e:
                self._json_response(500, {"error": str(e)})
        elif path == "/api/chat":
            try:
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length)) if length else {}
                result = self._handle_chat(body)
                self._json_response(200, result)
            except Exception as e:
                self._json_response(500, {"error": str(e)})
        elif path == "/api/auto-rates":
            try:
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length)) if length else {}
                spot = body.get("spot")
                if not spot:
                    self._json_response(400, {"error": "spot rate required"})
                    return
                result = rate_scraper.submit_rates(
                    spot=spot,
                    contract=body.get("contract"),
                    diesel=body.get("diesel"),
                    source=body.get("source", "manual"),
                )
                self._json_response(200, result)
            except Exception as e:
                self._json_response(500, {"error": str(e)})
        else:
            self._json_response(404, {"error": "Not found"})

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def _handle_api(self, path, params):
        try:
            if path == "/api/research":
                result = self._research_lane(params)
            elif path == "/api/fuel":
                result = doe_fuel.get_fuel_prices()
            elif path == "/api/sources":
                result = self._get_source_status()
            elif path == "/api/carrier":
                result = fmcsa.lookup_carrier(
                    dot_number=params.get("dot"),
                    mc_number=params.get("mc"),
                )
            elif path == "/api/market-indices":
                result = market_indices.get_market_indices()
            elif path == "/api/fuel/regional":
                result = doe_fuel.get_regional_prices()
            elif path == "/api/routes":
                o_city, o_state = parse_location(params.get("origin", ""))
                d_city, d_state = parse_location(params.get("destination", ""))
                regional_fuel = doe_fuel.get_regional_prices()
                result = routes.get_alternative_routes(o_city, o_state, d_city, d_state, regional_fuel)
            elif path == "/api/callprep":
                result = self._call_prep(params)
            elif path == "/api/crude":
                result = fred.get_crude_prices()
            elif path == "/api/indicators":
                result = fred.get_economic_indicators()
            elif path == "/api/auto-rates":
                if params.get("auto", "").lower() == "true":
                    result = rate_scraper.auto_pull()
                else:
                    result = rate_scraper.get_rates()
            elif path == "/api/health":
                result = {"status": "ok", "version": "1.0.0"}
            else:
                self._json_response(404, {"error": "Not found"})
                return

            self._json_response(200, result)

        except Exception as e:
            self._json_response(500, {"error": str(e)})

    def _research_lane(self, params):
        """Aggregate data from all sources for a lane."""
        origin = params.get("origin", "")
        dest = params.get("destination", "")
        equip = params.get("equipment", "dry-van")

        if not origin or not dest:
            return {"error": "origin and destination required"}

        o_city, o_state = parse_location(origin)
        d_city, d_state = parse_location(dest)
        eq = EQUIPMENT_MAP.get(equip, EQUIPMENT_MAP["dry-van"])

        fuel = doe_fuel.get_fuel_prices()
        spot = spot_rates.get_spot_rates(o_city, o_state, d_city, d_state, eq["spot"])
        contract = spot_rates.get_contract_rates(o_city, o_state, d_city, d_state, eq["spot"])
        history = spot_rates.get_lane_history(o_city, o_state, d_city, d_state, eq["spot"])
        capacity = spot_rates.get_capacity(o_city, o_state, d_city, d_state, eq["spot"])
        mkt_rates = market_rates.get_rates(o_city, o_state, d_city, d_state, eq["market"])
        prediction = rate_prediction.get_rate_prediction(
            o_state, d_state, eq["predict"],
            params.get("date"),
        )
        mkt_indices = market_indices.get_market_indices()

        avg_rpm = round(
            (spot["avg_rpm"] + mkt_rates["avg_rate_per_mile"] + prediction["predicted_rpm"]) / 3,
            2,
        )
        fsc = fuel["fsc_per_mile"]

        miles = self._estimate_miles(o_city, o_state, d_city, d_state)

        return {
            "lane": {
                "origin": origin,
                "destination": dest,
                "equipment": eq["label"],
                "miles": miles,
            },
            "fuel": fuel,
            "rates": {
                "consensus_rpm": avg_rpm,
                "fsc_per_mile": fsc,
                "all_in_rpm": round(avg_rpm + fsc, 2),
                "total_linehaul": round(miles * avg_rpm),
                "total_fuel": round(miles * fsc),
                "total_all_in": round(miles * (avg_rpm + fsc)),
            },
            "sources": {
                "spot_rate": spot,
                "contract_rate": contract,
                "market_avg": mkt_rates,
                "rate_prediction": prediction,
            },
            "capacity": capacity,
            "history": history,
            "market_indices": mkt_indices,
            "rate_distribution": {
                "p10": round((avg_rpm + fsc) * 0.82, 2),
                "p25": round((avg_rpm + fsc) * 0.90, 2),
                "p50": round(avg_rpm + fsc, 2),
                "p75": round((avg_rpm + fsc) * 1.10, 2),
                "p90": round((avg_rpm + fsc) * 1.22, 2),
            },
            "quote_recommendation": {
                "carrier_target_rpm": round((avg_rpm + fsc) * 0.93, 2),
                "customer_rpm": round((avg_rpm + fsc) * 1.12, 2),
                "margin_pct": 12,
                "strategy": "balanced",
            },
            "live_sources": sum(1 for s in [fuel, spot, mkt_rates, prediction] if s.get("live")),
            "total_sources": 4,
        }

    def _estimate_miles(self, o_city, o_state, d_city, d_state):
        """Rough mileage estimates for common lanes; falls back to a seed-based estimate."""
        known = {
            ("chicago", "il", "dallas", "tx"): 921,
            ("dallas", "tx", "chicago", "il"): 921,
            ("los angeles", "ca", "new york", "ny"): 2775,
            ("new york", "ny", "los angeles", "ca"): 2775,
            ("atlanta", "ga", "miami", "fl"): 662,
            ("miami", "fl", "atlanta", "ga"): 662,
            ("seattle", "wa", "phoenix", "az"): 1418,
            ("phoenix", "az", "seattle", "wa"): 1418,
        }
        key = (o_city.lower(), o_state.lower(), d_city.lower(), d_state.lower())
        if key in known:
            return known[key]
        seed = sum(ord(c) for c in f"{o_city}{d_city}")
        return 300 + (seed % 2500)

    def _call_prep(self, params):
        """Generate call prep data for a sales call."""
        origin = params.get("origin", "")
        dest = params.get("destination", "")
        equip = params.get("equipment", "dry-van")
        industry = params.get("industry", "general")
        company = params.get("company", "")

        lane_data = None
        if origin and dest:
            lane_data = self._research_lane(params)

        regional_fuel = doe_fuel.get_regional_prices()

        o_city, o_state = parse_location(origin) if origin else ("", "")
        d_city, d_state = parse_location(dest) if dest else ("", "")

        route_data = None
        if o_city and d_city:
            route_data = routes.get_alternative_routes(o_city, o_state, d_city, d_state, regional_fuel)

        talking_points = self._generate_talking_points(lane_data, regional_fuel, industry, route_data)
        objections = self._generate_objections(lane_data, regional_fuel)

        return {
            "company": company,
            "industry": industry,
            "lane_data": lane_data,
            "regional_fuel": regional_fuel,
            "routes": route_data,
            "talking_points": talking_points,
            "objections": objections,
        }

    def _generate_talking_points(self, lane_data, fuel, industry, route_data):
        points = []
        if lane_data:
            r = lane_data["rates"]
            cap = lane_data["capacity"]
            points.append({
                "topic": "Market Rate Intelligence",
                "point": f"This lane is running ${r['all_in_rpm']}/mi all-in right now. That puts a {lane_data['lane']['miles']}-mile haul at ${r['total_all_in']:,}.",
                "data": f"Consensus from 3 sources. Rate band: ${lane_data['rate_distribution']['p10']}–${lane_data['rate_distribution']['p90']}/mi.",
            })
            if cap["market"] == "tight":
                points.append({
                    "topic": "Capacity Alert",
                    "point": f"This corridor is tight right now — {cap['truck_to_load_ratio']}:1 truck-to-load. If your current broker can't cover, you'll be paying P75+ rates scrambling.",
                    "data": f"{cap['loads_posted_7d']} loads vs {cap['trucks_posted_7d']} trucks last 7 days.",
                })
            elif cap["market"] == "loose":
                points.append({
                    "topic": "Savings Opportunity",
                    "point": f"Capacity is loose at {cap['truck_to_load_ratio']}:1 — great time to lock in contract rates before the market tightens.",
                    "data": "Shipper-favored market. Negotiate aggressively.",
                })

        if fuel and fuel.get("national"):
            nat = fuel["national"]
            points.append({
                "topic": "Fuel Intelligence",
                "point": f"National diesel is at ${nat['price']}/gal — FSC running ${nat['fsc_per_mile']}/mi. I can show you exactly how fuel impacts your lanes.",
                "data": f"{'Live EIA data' if nat['live'] else 'Estimated'} as of {nat['as_of']}.",
            })
            regions = fuel.get("regions", {})
            cheapest = min(regions.items(), key=lambda x: x[1]["price"]) if regions else None
            priciest = max(regions.items(), key=lambda x: x[1]["price"]) if regions else None
            if cheapest and priciest:
                points.append({
                    "topic": "Regional Fuel Advantage",
                    "point": f"Fuel varies ${round(priciest[1]['price'] - cheapest[1]['price'], 2)}/gal across the country. {cheapest[1]['label']} is cheapest at ${cheapest[1]['price']}/gal.",
                    "data": f"Most expensive: {priciest[1]['label']} at ${priciest[1]['price']}/gal.",
                })

        if route_data and route_data.get("routes"):
            rt = route_data["routes"]
            if len(rt) > 1:
                shortest = rt[0]
                points.append({
                    "topic": "Route Optimization",
                    "point": f"I've got {len(rt)} route options for this lane. The direct route is {shortest['miles']} miles but I can also show bypass options that avoid congestion.",
                    "data": f"Season: {route_data['season']}. {route_data.get('recommendation', '')}",
                })

        industry_points = {
            "food_bev": {"topic": "Food & Beverage Expertise", "point": "Reefer capacity gets crushed during produce season (Apr-Jun) and holiday ramp-up (Sep-Nov). I track those surges weekly so you're never caught flat.", "data": "USDA produce reports + reefer OTRI tracking."},
            "manufacturing": {"topic": "Manufacturing Logistics", "point": "JIT supply chains can't afford tender rejections. I monitor OTRI daily and can flag when your lanes are at risk before your carriers reject.", "data": "National OTRI tracking + lane-specific capacity alerts."},
            "retail": {"topic": "Retail/E-Commerce", "point": "Peak season freight (Aug-Dec) can spike 20-30%. I'll give you rate forecasts 90 days out so you can budget accurately.", "data": "Seasonal rate modeling + capacity forecasting."},
            "construction": {"topic": "Construction Materials", "point": "Flatbed capacity swings hard with construction season. I track regional equipment availability so you get covered when others can't.", "data": "Flatbed-specific market indices."},
            "automotive": {"topic": "Automotive Supply Chain", "point": "Parts don't wait — a missed delivery shuts down a production line. I monitor your lanes in real-time and have backup carriers pre-vetted.", "data": "Real-time capacity monitoring + carrier benchmarking."},
        }
        if industry in industry_points:
            points.append(industry_points[industry])

        return points

    def _generate_objections(self, lane_data, fuel):
        objections = [
            {
                "objection": "We already have a broker",
                "response": "Every shipper needs a backup. When your primary can't cover — and in this market it happens — who do you call?",
                "data_hook": f"This lane had a rejection index above 10% recently. That means 1 in 10 contracted loads get rejected." if lane_data else "National tender rejection rates have been elevated — meaning carriers are dumping contracted loads.",
                "closer": "Let me be your insurance policy. I'll keep eyes on your lanes so when something falls through, you've got a number to call.",
            },
            {
                "objection": "Your rate is too high",
                "response": "Let me show you where that rate sits in the market.",
                "data_hook": f"The P10-P90 band for this lane is ${lane_data['rate_distribution']['p10']}–${lane_data['rate_distribution']['p90']}/mi. I'm quoting at P50 — the actual market rate. Below P25 and you get service failures." if lane_data else "I can pull up the exact rate distribution for any lane in 60 seconds. The carriers who quote below P25 are the ones who double-broker or no-show.",
                "closer": "The cheapest rate isn't the best rate — it's the rate where the truck actually shows up. I quote rates that get covered.",
            },
            {
                "objection": "We handle freight internally",
                "response": "Internal teams are great for core lanes. But what about surge capacity and spot needs?",
                "data_hook": f"Capacity is {'tight' if lane_data and lane_data['capacity']['market'] == 'tight' else 'shifting'} right now. Even Fortune 500 shippers use brokers for 20-30% of their freight." if lane_data else "Market capacity fluctuates weekly. Even the biggest shippers use brokers for surge and spot freight.",
                "closer": "I'm not trying to replace your team — I want to be the resource they call when they need an extra truck or a lane they don't run often.",
            },
            {
                "objection": "We need to see your carrier network first",
                "response": "Absolutely — transparency builds trust. I can pull carrier safety data in real-time.",
                "data_hook": "Every carrier I use gets FMCSA safety-vetted: authority status, insurance, safety rating, out-of-service history. I can show you the data on any carrier.",
                "closer": "I'll send you a carrier profile for any truck I put on your load. Full FMCSA data, insurance verification, safety score.",
            },
        ]
        return objections

    def _generate_morning_brief(self, body):
        regions = body.get("regions", ["southeast", "west"])
        equipment = body.get("equipment", ["van"])
        spread_entry = body.get("spread_entry")

        fuel_data = doe_fuel.get_fuel_prices()
        weather_data = weather.get_alerts(regions)
        indices = market_indices.get_market_indices()

        result = morning_brief.generate_brief(
            fuel_data=fuel_data,
            weather_alerts=weather_data,
            spread_entry=spread_entry,
            indices=indices,
            regions=regions,
            equipment=equipment,
        )
        return result

    def _handle_chat(self, body):
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return {"reply": "Chat requires ANTHROPIC_API_KEY to be set. Add it to your environment variables."}

        messages = body.get("messages", [])
        if not messages:
            return {"reply": "Send a message to get started."}

        fuel_data = doe_fuel.get_fuel_prices()
        fuel_ctx = ""
        if fuel_data:
            price = fuel_data.get("current_price_per_gallon", "N/A")
            fsc = fuel_data.get("fsc_per_mile", "N/A")
            fuel_ctx = f"Current diesel: ${price}/gal, FSC: ${fsc}/mi. "

        system_msg = (
            "You are a freight market mentor for a new broker sales rep who is learning the industry. "
            "Answer questions about freight brokerage, logistics terminology, market conditions, "
            "rate negotiation, carrier management, and sales strategies. "
            "Be concise but educational — explain WHY things work the way they do. "
            "Give practical examples and call scripts when relevant. "
            f"Current market context: {fuel_ctx}"
            "Only use public market knowledge. Never reference any employer, customer names, "
            "proprietary data, or confidential business information. "
            "Keep responses under 150 words. Format as plain text, not HTML."
        )

        api_messages = []
        for m in messages[-10:]:
            role = m.get("role", "user")
            content = m.get("content", "")
            if role in ("user", "assistant") and content:
                api_messages.append({"role": role, "content": content})

        if not api_messages:
            return {"reply": "Send a message to get started."}

        req_body = json.dumps({
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 512,
            "system": system_msg,
            "messages": api_messages,
        }).encode()

        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=req_body,
            headers={
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read())
                reply = result.get("content", [{}])[0].get("text", "No response")
                return {"reply": reply}
        except urllib.error.HTTPError as e:
            err_body = e.read().decode()[:200]
            return {"reply": f"API error ({e.code}): {err_body}"}
        except Exception as e:
            return {"reply": f"Error: {str(e)[:100]}"}

    def _get_source_status(self):
        return {
            "sources": [
                {"name": "DOE EIA (Fuel)", "status": "live" if doe_fuel.get_fuel_prices().get("live") else "fallback", "cost": "Free", "url": "https://www.eia.gov/opendata/register.php"},
                {"name": "FMCSA SAFER", "status": "live" if fmcsa.is_configured() else "stub", "cost": "Free", "url": "https://mobile.fmcsa.dot.gov/QCDevsite/"},
                {"name": "NOAA/NWS Weather", "status": "live", "cost": "Free", "url": "https://api.weather.gov"},
                {"name": "Morning Brief (Claude)", "status": "live" if morning_brief.is_configured() else "stub", "cost": "API usage", "url": ""},
                {"name": "FRED Economic Data", "status": "live" if fred.is_configured() else "stub", "cost": "Free", "url": "https://fred.stlouisfed.org/docs/api/api_key.html"},
                {"name": "Spot Rate (Sample)", "status": "sample", "cost": "Sample data", "url": ""},
                {"name": "Market Average (Sample)", "status": "sample", "cost": "Sample data", "url": ""},
                {"name": "Rate Prediction (Sample)", "status": "sample", "cost": "Sample data", "url": ""},
            ]
        }

    def _json_response(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data, indent=2).encode())

    def log_message(self, format, *args):
        if "/api/" in str(args[0]) if args else False:
            super().log_message(format, *args)


if __name__ == "__main__":
    print(f"\n  Logistics Market Watch Server")
    print(f"  {'=' * 40}")
    print(f"  Local:   http://localhost:{PORT}")
    print(f"  API:     http://localhost:{PORT}/api/research?origin=Chicago,IL&destination=Dallas,TX")
    print()

    sources = [
        ("EIA (Fuel)", "EIA_API_KEY", "Free"),
        ("FRED (Crude/Econ)", "FRED_API_KEY", "Free"),
        ("FMCSA", "FMCSA_API_KEY", "Free"),
        ("NOAA/NWS Weather", None, "Free"),
        ("Morning Brief", "ANTHROPIC_API_KEY", "API usage"),
    ]
    for name, env_var, cost in sources:
        status = "LIVE" if (env_var is None or os.environ.get(env_var)) else "stub"
        icon = "●" if status == "LIVE" else "○"
        print(f"  {icon} {name:<20} {status:<6}  ({cost})")

    print(f"\n  Set env vars for live data. Press Ctrl+C to stop.\n")

    server = http.server.HTTPServer(("", PORT), LMWHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Server stopped.")
        server.server_close()

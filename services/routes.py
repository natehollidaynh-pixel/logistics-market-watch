"""
Route Alternatives Engine

Provides alternative route suggestions for freight lanes with:
- Multiple route options (direct, bypass, scenic)
- Weather risk zones by season
- Known construction/congestion corridors
- Fuel cost estimates using regional prices
- Seasonal considerations
"""

from datetime import datetime

CORRIDORS = {
    ("chicago", "il", "dallas", "tx"): {
        "routes": [
            {
                "name": "I-55 / I-44 Direct",
                "highways": "I-55 S → I-44 W → I-35 S",
                "miles": 921,
                "hours": 14.5,
                "regions_crossed": ["midwest", "gulf_coast"],
                "congestion_zones": [
                    {"location": "St. Louis, MO (I-55/I-44 interchange)", "severity": "moderate", "peak_hours": "7-9am, 4-6pm"},
                ],
                "weather_risks": {
                    "winter": ["Ice on I-44 through Ozarks (Dec-Feb)", "Fog in Missouri River valley"],
                    "summer": ["Heat restrictions possible in TX (Jun-Aug)"],
                    "spring": ["Tornado alley risk through OK/TX (Mar-May)"],
                },
                "pros": "Shortest route, most direct",
                "cons": "St. Louis congestion, Ozark mountain grades",
            },
            {
                "name": "I-35 through Kansas City",
                "highways": "I-39 S → I-80 W → I-35 S",
                "miles": 972,
                "hours": 15.0,
                "regions_crossed": ["midwest", "gulf_coast"],
                "congestion_zones": [
                    {"location": "Kansas City, MO/KS (I-35/I-70 interchange)", "severity": "moderate", "peak_hours": "7-9am, 4-6pm"},
                ],
                "weather_risks": {
                    "winter": ["Blizzard risk on I-35 through KS (Dec-Feb)"],
                    "summer": ["Clear running"],
                    "spring": ["Tornado alley exposure through KS/OK (Mar-May)"],
                },
                "pros": "Avoids Ozark grades, good truck stops on I-35",
                "cons": "51 extra miles, KC metro congestion",
            },
            {
                "name": "I-57 / I-40 through Memphis",
                "highways": "I-57 S → I-55 S → I-40 W → I-30 W",
                "miles": 998,
                "hours": 15.5,
                "regions_crossed": ["midwest", "gulf_coast"],
                "congestion_zones": [
                    {"location": "Memphis, TN (I-40 bridge)", "severity": "high", "peak_hours": "All day — single bridge bottleneck"},
                ],
                "weather_risks": {
                    "winter": ["Generally milder southern route"],
                    "summer": ["Heat + humidity in MS/AR delta"],
                    "spring": ["Mississippi River flooding can close ramps (Apr-May)"],
                },
                "pros": "Milder winter weather, avoids Ozark grades",
                "cons": "77 extra miles, Memphis bridge bottleneck is notorious",
            },
        ],
    },
    ("los angeles", "ca", "new york", "ny"): {
        "routes": [
            {
                "name": "I-40 / I-81 Southern",
                "highways": "I-15 N → I-40 E → I-81 N → I-78 E",
                "miles": 2775,
                "hours": 42.0,
                "regions_crossed": ["west_coast", "rocky_mountain", "gulf_coast", "east_coast"],
                "congestion_zones": [
                    {"location": "Cajon Pass, CA (I-15)", "severity": "moderate", "peak_hours": "Steep grade, truck speed limits"},
                    {"location": "Albuquerque, NM", "severity": "low", "peak_hours": "Rush hours"},
                    {"location": "I-81 through VA (Roanoke-Harrisonburg)", "severity": "moderate", "peak_hours": "Mountain grades, truck traffic"},
                ],
                "weather_risks": {
                    "winter": ["Snow on Cajon Pass (Dec-Feb)", "Ice on I-40 Flagstaff, AZ", "I-81 mountain snow VA"],
                    "summer": ["Desert heat NM/AZ (tire blowout risk)"],
                    "spring": ["Wind storms across TX panhandle/NM"],
                },
                "pros": "Most common transcontinental route, well-serviced",
                "cons": "Mountain passes, desert heat in summer",
            },
            {
                "name": "I-80 Northern",
                "highways": "I-15 N → I-80 E → NJ Turnpike",
                "miles": 2805,
                "hours": 42.5,
                "regions_crossed": ["west_coast", "rocky_mountain", "midwest", "east_coast"],
                "congestion_zones": [
                    {"location": "Salt Lake City, UT", "severity": "low", "peak_hours": "Rush hours"},
                    {"location": "Omaha, NE / Council Bluffs, IA", "severity": "moderate", "peak_hours": "7-9am, 4-6pm"},
                    {"location": "NJ Turnpike / George Washington Bridge", "severity": "high", "peak_hours": "All day"},
                ],
                "weather_risks": {
                    "winter": ["Donner Pass snow closures (Nov-Mar)", "Wyoming wind/blizzard on I-80", "Nebraska blizzards"],
                    "summer": ["Clear running"],
                    "spring": ["Nebraska flooding (Mar-Apr)"],
                },
                "pros": "Flatter through Midwest, avoids desert heat",
                "cons": "Severe winter closures at Donner Pass, Wyoming wind",
            },
            {
                "name": "I-10 / I-20 Deep South",
                "highways": "I-10 E → I-20 E → I-95 N",
                "miles": 2910,
                "hours": 44.0,
                "regions_crossed": ["west_coast", "gulf_coast", "east_coast"],
                "congestion_zones": [
                    {"location": "Houston, TX (I-10/I-610)", "severity": "high", "peak_hours": "7-10am, 3-7pm"},
                    {"location": "Atlanta, GA (I-20/I-85)", "severity": "high", "peak_hours": "7-10am, 4-7pm"},
                    {"location": "I-95 NJ corridor", "severity": "high", "peak_hours": "All day"},
                ],
                "weather_risks": {
                    "winter": ["Generally mild — best winter route"],
                    "summer": ["Hurricane risk Gulf Coast (Jun-Nov)", "Extreme heat TX"],
                    "spring": ["Flooding risk Gulf Coast"],
                },
                "pros": "Best winter route, no mountain passes",
                "cons": "135 extra miles, Houston/Atlanta congestion, hurricane season risk",
            },
        ],
    },
    ("atlanta", "ga", "miami", "fl"): {
        "routes": [
            {
                "name": "I-75 Direct",
                "highways": "I-75 S → Florida Turnpike → I-95 S",
                "miles": 662,
                "hours": 10.0,
                "regions_crossed": ["east_coast"],
                "congestion_zones": [
                    {"location": "Macon, GA (I-75/I-16)", "severity": "low", "peak_hours": "Rush hours"},
                    {"location": "Orlando, FL (I-4/I-75)", "severity": "moderate", "peak_hours": "7-9am, 4-7pm"},
                    {"location": "Fort Lauderdale/Miami metro", "severity": "high", "peak_hours": "7-10am, 3-7pm"},
                ],
                "weather_risks": {
                    "winter": ["Fog in central GA/FL (Dec-Feb mornings)"],
                    "summer": ["Hurricane risk (Jun-Nov)", "Afternoon thunderstorms daily in FL"],
                    "spring": ["Generally clear"],
                },
                "pros": "Most direct, well-serviced corridor",
                "cons": "Orlando construction, Miami metro congestion",
            },
            {
                "name": "I-95 Coastal",
                "highways": "I-85 S → I-95 S",
                "miles": 710,
                "hours": 10.5,
                "regions_crossed": ["east_coast"],
                "congestion_zones": [
                    {"location": "Jacksonville, FL (I-95/I-10)", "severity": "moderate", "peak_hours": "Rush hours"},
                    {"location": "Daytona Beach construction", "severity": "moderate", "peak_hours": "All day"},
                    {"location": "Fort Lauderdale/Miami", "severity": "high", "peak_hours": "7-10am, 3-7pm"},
                ],
                "weather_risks": {
                    "winter": ["Fog along coastal SC/GA"],
                    "summer": ["Hurricane risk — most exposed coastal route"],
                    "spring": ["Clear"],
                },
                "pros": "Avoids Orlando, good for east FL destinations",
                "cons": "48 extra miles, more hurricane exposure",
            },
        ],
    },
    ("las vegas", "nv", "los angeles", "ca"): {
        "routes": [
            {
                "name": "I-15 Direct",
                "highways": "I-15 S",
                "miles": 270,
                "hours": 4.0,
                "regions_crossed": ["west_coast"],
                "congestion_zones": [
                    {"location": "Primm/Stateline, NV", "severity": "moderate", "peak_hours": "Sunday evenings (weekend returns)"},
                    {"location": "Cajon Pass, CA", "severity": "moderate", "peak_hours": "Steep downgrade, truck restrictions"},
                    {"location": "Ontario/LA Basin", "severity": "high", "peak_hours": "6-10am, 3-7pm"},
                ],
                "weather_risks": {
                    "winter": ["Snow on Cajon Pass (Dec-Feb, rare but severe)"],
                    "summer": ["Extreme desert heat Baker/Barstow (120°F+)"],
                    "spring": ["Wind storms Mojave Desert"],
                },
                "pros": "Only practical route, very direct",
                "cons": "Cajon Pass grades, extreme summer heat, Sunday traffic",
            },
        ],
    },
    ("las vegas", "nv", "phoenix", "az"): {
        "routes": [
            {
                "name": "US-93 / I-40 / I-17",
                "highways": "US-93 S → I-40 E → I-17 S",
                "miles": 300,
                "hours": 4.5,
                "regions_crossed": ["west_coast"],
                "congestion_zones": [
                    {"location": "Hoover Dam area (US-93)", "severity": "moderate", "peak_hours": "Tourist traffic, tight curves"},
                    {"location": "Phoenix metro I-17/I-10", "severity": "high", "peak_hours": "7-9am, 4-6pm"},
                ],
                "weather_risks": {
                    "winter": ["Flagstaff snow on I-40 (Dec-Feb)"],
                    "summer": ["Extreme heat entire route (Jun-Sep)", "Monsoon flash floods (Jul-Sep)"],
                    "spring": ["Dust storms (haboobs) Phoenix area"],
                },
                "pros": "Scenic, avoids California congestion",
                "cons": "Mountain grades through Flagstaff, extreme summer heat",
            },
            {
                "name": "US-93 Direct / I-10",
                "highways": "US-93 S → US-60 E → I-10 E",
                "miles": 285,
                "hours": 4.5,
                "regions_crossed": ["west_coast"],
                "congestion_zones": [
                    {"location": "Wickenburg, AZ", "severity": "low", "peak_hours": "Minimal"},
                ],
                "weather_risks": {
                    "winter": ["Generally mild"],
                    "summer": ["Extreme desert heat (120°F+)", "Monsoon flash flooding"],
                    "spring": ["Dust storms"],
                },
                "pros": "Shorter, avoids Flagstaff elevation",
                "cons": "Two-lane sections on US-93, limited services",
            },
        ],
    },
    ("las vegas", "nv", "salt lake city", "ut"): {
        "routes": [
            {
                "name": "I-15 Direct",
                "highways": "I-15 N",
                "miles": 420,
                "hours": 6.0,
                "regions_crossed": ["west_coast", "rocky_mountain"],
                "congestion_zones": [
                    {"location": "St. George, UT (construction zone)", "severity": "moderate", "peak_hours": "All day"},
                    {"location": "Provo/Orem, UT (I-15)", "severity": "moderate", "peak_hours": "7-9am, 4-6pm"},
                ],
                "weather_risks": {
                    "winter": ["Snow through Virgin River Gorge, UT (Dec-Feb)", "Black ice Cedar City to Scipio", "Blizzard risk north of Nephi"],
                    "summer": ["Clear running, desert heat southern section"],
                    "spring": ["Rockslides in Virgin River Gorge"],
                },
                "pros": "Only practical route, scenic through gorge",
                "cons": "Winter weather severe, mountain grades throughout",
            },
        ],
    },
    ("las vegas", "nv", "denver", "co"): {
        "routes": [
            {
                "name": "I-15 / I-70 through Utah",
                "highways": "I-15 N → I-70 E",
                "miles": 752,
                "hours": 11.0,
                "regions_crossed": ["west_coast", "rocky_mountain"],
                "congestion_zones": [
                    {"location": "Denver metro I-70/I-25", "severity": "high", "peak_hours": "7-9am, 4-6pm"},
                    {"location": "Eisenhower Tunnel, CO", "severity": "moderate", "peak_hours": "Weekend ski traffic"},
                ],
                "weather_risks": {
                    "winter": ["I-70 Vail Pass closures (Nov-Mar)", "Eisenhower Tunnel chain laws", "Glenwood Canyon closures"],
                    "summer": ["Rockslides in Glenwood Canyon"],
                    "spring": ["Late-season blizzards on I-70 (Apr-May)"],
                },
                "pros": "Scenic, well-maintained",
                "cons": "High mountain passes (11,000ft+), frequent winter closures",
            },
            {
                "name": "US-93 / I-40 / I-25 Southern",
                "highways": "US-93 S → I-40 E → I-25 N",
                "miles": 835,
                "hours": 12.5,
                "regions_crossed": ["west_coast", "rocky_mountain"],
                "congestion_zones": [
                    {"location": "Albuquerque, NM (I-40/I-25)", "severity": "moderate", "peak_hours": "Rush hours"},
                    {"location": "Colorado Springs / Denver", "severity": "moderate", "peak_hours": "Rush hours"},
                ],
                "weather_risks": {
                    "winter": ["Raton Pass snow (I-25 NM/CO border)", "Wind on I-25 through NM"],
                    "summer": ["Desert heat through AZ/NM"],
                    "spring": ["Wind storms NM"],
                },
                "pros": "Avoids high mountain passes, lower elevation",
                "cons": "83 extra miles, desert section",
            },
        ],
    },
    ("seattle", "wa", "phoenix", "az"): {
        "routes": [
            {
                "name": "I-5 / I-505 / I-80 / US-93",
                "highways": "I-5 S → I-505 S → I-80 E → US-93 S → I-40 E → I-17 S",
                "miles": 1418,
                "hours": 21.0,
                "regions_crossed": ["west_coast", "rocky_mountain"],
                "congestion_zones": [
                    {"location": "Sacramento, CA", "severity": "moderate", "peak_hours": "Rush hours"},
                    {"location": "Phoenix metro", "severity": "high", "peak_hours": "7-9am, 4-6pm"},
                ],
                "weather_risks": {
                    "winter": ["Siskiyou Pass OR/CA (I-5) snow/ice", "Donner Pass (I-80) closures"],
                    "summer": ["Desert heat NV/AZ section"],
                    "spring": ["Cascades fog/rain"],
                },
                "pros": "Most common routing",
                "cons": "Mountain passes, length",
            },
            {
                "name": "I-84 / I-15 / I-40 Inland",
                "highways": "I-84 E → I-15 S → I-40 E → I-17 S",
                "miles": 1485,
                "hours": 22.0,
                "regions_crossed": ["west_coast", "rocky_mountain"],
                "congestion_zones": [
                    {"location": "Boise, ID", "severity": "low", "peak_hours": "Rush hours"},
                    {"location": "Salt Lake City, UT", "severity": "moderate", "peak_hours": "Rush hours"},
                ],
                "weather_risks": {
                    "winter": ["I-84 Blue Mountains OR snow", "I-15 UT blizzards"],
                    "summer": ["Clear, hot through NV/AZ"],
                    "spring": ["Wind on I-84 Columbia Gorge"],
                },
                "pros": "Avoids California traffic, good winter alternative to Siskiyou",
                "cons": "67 extra miles, more rural",
            },
        ],
    },
}


def get_alternative_routes(o_city, o_state, d_city, d_state, regional_fuel=None):
    key = (o_city.lower().strip(), o_state.lower().strip(),
           d_city.lower().strip(), d_state.lower().strip())

    corridor = CORRIDORS.get(key)
    if not corridor:
        reverse_key = (key[2], key[3], key[0], key[1])
        corridor = CORRIDORS.get(reverse_key)
        if corridor:
            corridor = _reverse_corridor(corridor)

    if not corridor:
        return _generate_generic_routes(o_city, o_state, d_city, d_state, regional_fuel)

    month = datetime.now().month
    season = _get_season(month)

    routes = []
    for route in corridor["routes"]:
        fuel_cost = _estimate_fuel_cost(route["miles"], route.get("regions_crossed", []), regional_fuel)
        weather = route["weather_risks"].get(season, [])
        routes.append({
            "name": route["name"],
            "highways": route["highways"],
            "miles": route["miles"],
            "estimated_hours": route["hours"],
            "fuel_cost_estimate": fuel_cost,
            "congestion_zones": route["congestion_zones"],
            "current_weather_risks": weather,
            "season": season,
            "pros": route["pros"],
            "cons": route["cons"],
        })

    routes.sort(key=lambda r: r["miles"])

    return {
        "origin": f"{o_city}, {o_state}",
        "destination": f"{d_city}, {d_state}",
        "routes": routes,
        "season": season,
        "recommendation": _recommend_route(routes, season),
    }


def _reverse_corridor(corridor):
    reversed_routes = []
    for route in corridor["routes"]:
        r = dict(route)
        r["congestion_zones"] = list(reversed(r["congestion_zones"]))
        reversed_routes.append(r)
    return {"routes": reversed_routes}


def _get_season(month):
    if month in (12, 1, 2):
        return "winter"
    elif month in (3, 4, 5):
        return "spring"
    elif month in (6, 7, 8):
        return "summer"
    return "fall"


def _estimate_fuel_cost(miles, regions, regional_fuel):
    if not regional_fuel or not regional_fuel.get("regions"):
        avg_price = 3.80
    else:
        prices = []
        for reg in regions:
            r = regional_fuel["regions"].get(reg)
            if r:
                prices.append(r["price"])
        avg_price = sum(prices) / len(prices) if prices else regional_fuel.get("national", {}).get("price", 3.80)

    gallons = miles / 6.0
    return round(gallons * avg_price, 2)


def _recommend_route(routes, season):
    if not routes:
        return "No route data available"

    if season == "winter":
        best = min(routes, key=lambda r: len(r["current_weather_risks"]) * 100 + r["miles"])
        if best["current_weather_risks"]:
            return f"Winter advisory: {best['name']} has fewest weather risks but watch for {best['current_weather_risks'][0]}."
        return f"{best['name']} recommended — fewest winter hazards."

    best = min(routes, key=lambda r: r["miles"])
    return f"{best['name']} recommended — shortest route at {best['miles']} miles."


def _generate_generic_routes(o_city, o_state, d_city, d_state, regional_fuel):
    seed = sum(ord(c) for c in f"{o_city}{d_city}")
    base_miles = 300 + (seed % 2500)
    month = datetime.now().month
    season = _get_season(month)

    fuel_cost = _estimate_fuel_cost(base_miles, [], regional_fuel)

    routes = [
        {
            "name": "Interstate Direct",
            "highways": f"Primary interstate corridor",
            "miles": base_miles,
            "estimated_hours": round(base_miles / 55, 1),
            "fuel_cost_estimate": fuel_cost,
            "congestion_zones": [
                {"location": f"Metro areas along route", "severity": "moderate", "peak_hours": "Rush hours"},
            ],
            "current_weather_risks": [f"Check weather advisories for {season} conditions"],
            "season": season,
            "pros": "Most direct, well-serviced",
            "cons": "Metro congestion at endpoints",
        },
        {
            "name": "Bypass Route",
            "highways": f"Secondary highway corridor",
            "miles": round(base_miles * 1.08),
            "estimated_hours": round(base_miles * 1.08 / 55, 1),
            "fuel_cost_estimate": round(fuel_cost * 1.08, 2),
            "congestion_zones": [],
            "current_weather_risks": [f"Check weather advisories for {season} conditions"],
            "season": season,
            "pros": "Avoids major metro congestion, fewer tolls",
            "cons": f"{round(base_miles * 0.08)} extra miles, fewer services",
        },
    ]

    return {
        "origin": f"{o_city}, {o_state}",
        "destination": f"{d_city}, {d_state}",
        "routes": routes,
        "season": season,
        "recommendation": f"Direct route recommended at {base_miles} miles. Add specific corridor data for detailed routing.",
    }

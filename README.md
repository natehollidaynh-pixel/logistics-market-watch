# Logistics Market Watch (LMW)

A personal freight market-analysis and learning tool for a new freight broker
sales rep.

## What this is

LMW aggregates public freight market data into one dashboard: diesel and crude
prices, spot vs. contract rate spreads, rate range estimates, carrier safety
lookups, and a morning brief. It is a study and preparation tool, not a
quoting or CRM system.

## Ownership and data policy

- Built entirely on my own time and personal hardware before January 4, 2027.
- First commit: `0bdb971` — December 8, 2026.
- Uses **only public data** (EIA, FMCSA, NOAA) or data I pay for under my
  own license.
- **Stores no employer data** of any kind: no customer names, contacts,
  shipping volumes, lanes, customer rates, carrier rates, carrier lists, load
  history, or margins per customer.
- Personal stats (spread entries, weekly numbers) stay in local files on my
  machine and are git-ignored.

## How to run

```bash
# Clone
git clone git@github.com:natehollidaynh-pixel/logistics-market-watch.git
cd logistics-market-watch

# Set environment variables (copy .env.example or export manually)
export PORT=8080
export EIA_API_KEY=your_eia_key        # free from eia.gov
export FMCSA_API_KEY=your_fmcsa_key    # free WebKey from FMCSA
# Optional:
# export ANTHROPIC_API_KEY=your_key    # for Morning Brief AI summary

# Start
python server.py
# Open http://localhost:8080
```

No pip dependencies are required — the server uses Python 3 standard library
only. The front end loads TradingView Lightweight Charts from CDN.

## Deployment

The app deploys to Railway via Nixpacks. Set the same environment variables in
the Railway dashboard.

## License

All rights reserved. This software is not open source.

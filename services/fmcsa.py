"""
FMCSA SAFER Carrier Lookup — FREE, LIVE

The Federal Motor Carrier Safety Administration provides free carrier data:
- Carrier safety ratings
- Insurance status
- Authority status (MC/DOT numbers)
- Inspection and crash history

No API key needed for basic lookups. The SAFER web system is public.
For bulk/API access: https://ai.fmcsa.dot.gov/hhg/SearchForm.asp

Also available: FMCSA's Registration API (requires free key):
https://mobile.fmcsa.dot.gov/QCDevsite/docs/apiDoc
"""

import urllib.request
import urllib.error
import json
import os

FMCSA_API_BASE = "https://mobile.fmcsa.dot.gov/qc/services"


def is_configured():
    return bool(os.environ.get("FMCSA_API_KEY"))


def lookup_carrier(dot_number=None, mc_number=None):
    """
    Look up a carrier's safety and authority information.

    When live with API key: GET /carriers/{dot_number}?webKey={key}
    Free key registration: https://mobile.fmcsa.dot.gov/QCDevsite/
    """
    api_key = os.environ.get("FMCSA_API_KEY")

    if api_key and dot_number:
        return _fetch_live(dot_number, api_key)

    return _stub_carrier(dot_number or mc_number or "unknown")


def _fetch_live(dot_number, api_key):
    url = f"{FMCSA_API_BASE}/carriers/{dot_number}?webKey={api_key}"
    try:
        req = urllib.request.Request(url)
        req.add_header("User-Agent", "LMW/1.0")
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())

        content = data.get("content", {})
        carrier = content.get("carrier", {})

        return {
            "source": "FMCSA API",
            "live": True,
            "dot_number": carrier.get("dotNumber"),
            "legal_name": carrier.get("legalName"),
            "dba_name": carrier.get("dbaName"),
            "carrier_operation": carrier.get("carrierOperation", {}).get("carrierOperationDesc"),
            "safety_rating": carrier.get("safetyRating"),
            "safety_rating_date": carrier.get("safetyRatingDate"),
            "insurance_status": "Active" if carrier.get("bipdInsuranceOnFile") == "Y" else "Unknown",
            "total_drivers": carrier.get("totalDrivers"),
            "total_power_units": carrier.get("totalPowerUnits"),
            "out_of_service": carrier.get("statusCode") == "X",
        }
    except (urllib.error.URLError, json.JSONDecodeError, KeyError) as e:
        return _stub_carrier(str(dot_number))


def _stub_carrier(identifier):
    return {
        "source": "FMCSA (stub — set FMCSA_API_KEY for live lookups, free at mobile.fmcsa.dot.gov)",
        "live": False,
        "dot_number": identifier,
        "legal_name": "Sample Carrier LLC",
        "safety_rating": "Satisfactory",
        "insurance_status": "Active",
        "total_drivers": 45,
        "total_power_units": 38,
        "out_of_service": False,
    }

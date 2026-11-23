import json
import math
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from bungeo_agent.themes import get_theme


def geocode_location(location_description: str) -> tuple[float, float]:
    """Resolve a single unambiguous address or administrative-area reference point."""
    address = location_description.strip()
    if not address:
        raise ValueError("Provide a region or address to search.")
    api_key = os.getenv("GOOGLE_MAPS_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Set GOOGLE_MAPS_API_KEY and enable Google Maps Geocoding API with billing."
        )
    theme = get_theme()
    parameters = urlencode({
        "address": address,
        "language": theme.geocoding_language,
        "region": theme.geocoding_region,
        "key": api_key,
    })
    try:
        with urlopen(
            f"https://maps.googleapis.com/maps/api/geocode/json?{parameters}",
            timeout=10,
        ) as response:
            payload = json.load(response)
    except HTTPError as error:
        raise RuntimeError(
            f"Google Maps geocoding HTTP error {error.code}. Check API access and quota."
        ) from None
    except (URLError, TimeoutError):
        raise RuntimeError("Google Maps geocoding connection failed. Try again.") from None
    except (ValueError, UnicodeDecodeError):
        raise RuntimeError("Google Maps geocoding returned invalid JSON.") from None

    if not isinstance(payload, dict):
        raise RuntimeError("Google Maps geocoding returned an invalid response.")
    status = payload.get("status")
    if status == "ZERO_RESULTS":
        raise ValueError("Location not found. Provide a more specific region or address.")
    if status != "OK":
        diagnostic = payload.get("error_message")
        detail = (
            f" {diagnostic.replace(api_key, '[REDACTED]')}"
            if isinstance(diagnostic, str)
            else ""
        )
        raise RuntimeError(
            f"Google Maps geocoding failed ({status}).{detail} "
            "Check API access, billing, and quota."
        )
    results = payload.get("results")
    if not isinstance(results, list) or not results:
        raise RuntimeError("Google Maps geocoding returned no results with OK status.")
    if len(results) != 1:
        raise ValueError(
            "Location is ambiguous. Provide a city, district, or more specific address."
        )
    result = results[0]
    if not isinstance(result, dict):
        raise RuntimeError("Google Maps geocoding returned an invalid result.")
    if result.get("partial_match"):
        raise ValueError(
            "Location only partially matched. Provide a more specific region or address."
        )
    geometry = result.get("geometry")
    location = geometry.get("location") if isinstance(geometry, dict) else None
    if not isinstance(location, dict):
        raise RuntimeError("Google Maps geocoding returned no coordinates.")
    latitude, longitude = location.get("lat"), location.get("lng")
    if (
        isinstance(latitude, bool)
        or isinstance(longitude, bool)
        or not isinstance(latitude, (int, float))
        or not isinstance(longitude, (int, float))
        or not math.isfinite(latitude)
        or not math.isfinite(longitude)
        or not -90 <= latitude <= 90
        or not -180 <= longitude <= 180
    ):
        raise RuntimeError("Google Maps geocoding returned invalid coordinates.")
    return float(latitude), float(longitude)

"""The current weather at the shop's city for the greeting tile of the dashboard, from Open-Meteo
(https://open-meteo.com, free and without an API key).

The city is looked up with Open-Meteo's geocoding, then its current temperature and weather code are fetched. The
result is cached for half an hour; a failing service is logged and asked again only after five minutes, so the
dashboard never waits on it more than once in a while.
"""

import hashlib
import json
import logging
from typing import Any, TypedDict
from urllib.parse import urlencode
from urllib.request import urlopen

from django.core.cache import cache
from django.utils.functional import Promise
from django.utils.translation import pgettext_lazy

logger = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT_SECONDS = 3
CACHE_SECONDS = 30 * 60
FAILURE_CACHE_SECONDS = 5 * 60


class Weather(TypedDict):
    """The current weather at a city: its name as Open-Meteo knows it, the temperature in °C and the WMO weather
    code."""

    city: str
    temperature: float
    code: int


# The WMO weather codes Open-Meteo uses, grouped as https://open-meteo.com/en/docs describes them.
_DESCRIPTIONS: list[tuple[range, Promise]] = [
    (range(0, 1), pgettext_lazy("manage", "Clear sky")),
    (range(1, 3), pgettext_lazy("manage", "Partly cloudy")),
    (range(3, 4), pgettext_lazy("manage", "Overcast")),
    (range(45, 49), pgettext_lazy("manage", "Fog")),
    (range(51, 58), pgettext_lazy("manage", "Drizzle")),
    (range(61, 68), pgettext_lazy("manage", "Rain")),
    (range(71, 78), pgettext_lazy("manage", "Snow")),
    (range(80, 83), pgettext_lazy("manage", "Rain showers")),
    (range(85, 87), pgettext_lazy("manage", "Snow showers")),
    (range(95, 100), pgettext_lazy("manage", "Thunderstorm")),
]


def describe(code: int) -> Promise | None:
    """The description of the WMO weather ``code``, or ``None`` for a code Open-Meteo does not use."""
    return next((text for codes, text in _DESCRIPTIONS if code in codes), None)


def _fetch(url: str, params: dict[str, object]) -> dict[str, Any]:
    """The JSON answer of Open-Meteo (untyped, so its keys are checked where they are read)."""
    # The URLs are the https constants above, so no other scheme can be opened.
    with urlopen(f"{url}?{urlencode(params)}", timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
        return json.loads(response.read())


def get_weather(city: str, country_code: str | None) -> Weather | None:
    """Returns the current weather at ``city`` (in the country ``country_code``, if given), or ``None`` without a
    city, for a city Open-Meteo does not know, or when the service fails (logged as a warning with the traceback)."""
    city = city.strip()
    if not city:
        return None
    key = "lfs-dashboard-weather-" + hashlib.sha256(f"{city}|{country_code}".encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached or None
    try:
        params: dict[str, object] = {"name": city, "count": 1}
        if country_code:
            params["countryCode"] = country_code.upper()
        place = _fetch(GEOCODING_URL, params).get("results", [None])[0]
        weather: Weather | None = None
        if place is not None:
            current = _fetch(
                FORECAST_URL,
                {
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "current": "temperature_2m,weather_code",
                },
            )["current"]
            weather = {
                "city": place["name"],
                "temperature": float(current["temperature_2m"]),
                "code": int(current["weather_code"]),
            }
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        logger.warning("Getting the weather at %s for the dashboard failed", city, exc_info=True)
        cache.set(key, {}, FAILURE_CACHE_SECONDS)
        return None
    cache.set(key, weather or {}, CACHE_SECONDS)
    return weather

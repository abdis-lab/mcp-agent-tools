"""Async weather tool using Open-Meteo (no API key needed)."""

from __future__ import annotations

from typing import Optional

import httpx

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = httpx.Timeout(5.0, connect=3.0)

WEATHER_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "rime fog",
    51: "light drizzle", 53: "drizzle", 55: "dense drizzle", 61: "light rain", 63: "rain",
    65: "heavy rain", 71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers",
    81: "heavy rain showers", 95: "thunderstorm",
}


class WeatherToolError(ValueError):
    pass


async def get_weather(city: str, transport: Optional[httpx.AsyncBaseTransport] = None) -> dict:
    city = (city or "").strip()
    if not city or len(city) > 80:
        raise WeatherToolError("Give a city name (1-80 characters).")
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, transport=transport) as client:
            geo = await client.get(GEOCODE_URL, params={"name": city, "count": 1})
            geo.raise_for_status()
            results = geo.json().get("results") or []
            if not results:
                raise WeatherToolError(f"No location found for '{city}'.")
            place = results[0]
            wx = await client.get(
                FORECAST_URL,
                params={
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "current": "temperature_2m,wind_speed_10m,weather_code",
                },
            )
            wx.raise_for_status()
            current = wx.json()["current"]
    except WeatherToolError:
        raise
    except httpx.TimeoutException:
        raise WeatherToolError("The weather service timed out. Try again.") from None
    except (httpx.HTTPError, KeyError, ValueError):
        raise WeatherToolError("The weather service is unavailable right now.") from None
    return {
        "location": f"{place.get('name')}, {place.get('country', '')}".strip(", "),
        "temperature_c": current.get("temperature_2m"),
        "wind_speed_kmh": current.get("wind_speed_10m"),
        "conditions": WEATHER_CODES.get(current.get("weather_code"), "unknown"),
        "time": current.get("time"),
    }

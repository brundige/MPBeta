"""Weather service using Open-Meteo (free, no API key required)."""

import logging
from datetime import date, datetime

import httpx

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


async def get_forecast(
    latitude: float,
    longitude: float,
    target_date: date | None = None,
) -> dict | None:
    """Fetch weather forecast for a location.

    Returns hourly data for the target date (defaults to today):
    {
        "date": "2024-03-15",
        "hourly": [
            {"hour": 8, "temp_f": 55, "precip_chance": 10, "cloud_cover": 20,
             "wind_mph": 5, "is_sunny": True, "condition": "clear"},
            ...
        ],
        "summary": {"high_f": 72, "low_f": 45, "max_precip_chance": 20, "avg_cloud_cover": 30}
    }
    """
    if target_date is None:
        target_date = date.today()

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "temperature_2m,precipitation_probability,cloud_cover,wind_speed_10m",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "start_date": target_date.isoformat(),
        "end_date": target_date.isoformat(),
        "timezone": "auto",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(OPEN_METEO_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as e:
        logger.error(f"Weather fetch failed: {e}")
        return None

    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    temps = hourly.get("temperature_2m", [])
    precips = hourly.get("precipitation_probability", [])
    clouds = hourly.get("cloud_cover", [])
    winds = hourly.get("wind_speed_10m", [])

    hours = []
    for i, t in enumerate(times):
        hour = int(t.split("T")[1].split(":")[0])
        temp = temps[i] if i < len(temps) else None
        precip = precips[i] if i < len(precips) else 0
        cloud = clouds[i] if i < len(clouds) else 0
        wind = winds[i] if i < len(winds) else 0

        is_sunny = cloud < 40 and precip < 20
        if precip >= 50:
            condition = "rainy"
        elif cloud >= 70:
            condition = "overcast"
        elif cloud >= 40:
            condition = "partly_cloudy"
        else:
            condition = "clear"

        hours.append({
            "hour": hour,
            "temp_f": temp,
            "precip_chance": precip,
            "cloud_cover": cloud,
            "wind_mph": wind,
            "is_sunny": is_sunny,
            "condition": condition,
        })

    # Filter to climbing hours (6am - 8pm)
    climbing_hours = [h for h in hours if 6 <= h["hour"] <= 20]
    all_temps = [h["temp_f"] for h in climbing_hours if h["temp_f"] is not None]

    return {
        "date": target_date.isoformat(),
        "latitude": latitude,
        "longitude": longitude,
        "hourly": hours,
        "climbing_hours": climbing_hours,
        "summary": {
            "high_f": max(all_temps) if all_temps else None,
            "low_f": min(all_temps) if all_temps else None,
            "max_precip_chance": max((h["precip_chance"] for h in climbing_hours), default=0),
            "avg_cloud_cover": (
                round(sum(h["cloud_cover"] for h in climbing_hours) / len(climbing_hours))
                if climbing_hours else 0
            ),
        },
    }


def classify_conditions(summary: dict) -> str:
    """Classify the day's conditions for route selection strategy.

    Returns: 'hot_sunny', 'cold_sunny', 'rainy', 'neutral'
    """
    high = summary.get("high_f")
    precip = summary.get("max_precip_chance", 0)
    cloud = summary.get("avg_cloud_cover", 50)

    if precip >= 50:
        return "rainy"
    if high is not None and high >= 80 and cloud < 50:
        return "hot_sunny"
    if high is not None and high <= 50 and cloud < 50:
        return "cold_sunny"
    return "neutral"

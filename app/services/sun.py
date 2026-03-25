"""Sun exposure calculations.

Computes solar azimuth/altitude for a given time and location,
then determines if a wall with a given aspect would be in sun or shade.
"""

import math
from datetime import datetime, date, timezone


def solar_position(lat: float, lon: float, dt: datetime) -> dict:
    """Calculate solar azimuth and altitude for a given time and location.

    Uses the NOAA solar position algorithm (simplified).
    Returns {"azimuth": degrees_from_north, "altitude": degrees_above_horizon}
    """
    # Julian day
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    jd = (dt.timestamp() / 86400.0) + 2440587.5
    n = jd - 2451545.0

    # Mean longitude and anomaly
    L = (280.460 + 0.9856474 * n) % 360
    g = math.radians((357.528 + 0.9856003 * n) % 360)

    # Ecliptic longitude
    lam = math.radians(L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))

    # Obliquity
    eps = math.radians(23.439 - 0.0000004 * n)

    # Right ascension and declination
    sin_lam = math.sin(lam)
    cos_lam = math.cos(lam)
    ra = math.atan2(math.cos(eps) * sin_lam, cos_lam)
    dec = math.asin(math.sin(eps) * sin_lam)

    # Greenwich mean sidereal time
    gmst = (280.46061837 + 360.98564736629 * n) % 360

    # Local hour angle
    ha = math.radians(gmst + lon - math.degrees(ra))

    lat_rad = math.radians(lat)

    # Altitude
    sin_alt = (
        math.sin(lat_rad) * math.sin(dec)
        + math.cos(lat_rad) * math.cos(dec) * math.cos(ha)
    )
    altitude = math.degrees(math.asin(max(-1, min(1, sin_alt))))

    # Azimuth
    cos_az = (math.sin(dec) - math.sin(lat_rad) * sin_alt) / (
        math.cos(lat_rad) * math.cos(math.asin(max(-1, min(1, sin_alt))))
        + 1e-10
    )
    cos_az = max(-1, min(1, cos_az))
    azimuth = math.degrees(math.acos(cos_az))
    if math.sin(ha) > 0:
        azimuth = 360 - azimuth

    return {"azimuth": round(azimuth, 1), "altitude": round(altitude, 1)}


def wall_sun_exposure(
    wall_aspect: float | None,
    solar_azimuth: float,
    solar_altitude: float,
) -> str:
    """Determine if a wall is in sun or shade given solar position.

    wall_aspect: compass direction the wall faces (degrees from north).
        None means unknown/no aspect data.
    Returns: 'sun', 'shade', or 'unknown'
    """
    if wall_aspect is None or solar_altitude <= 0:
        return "unknown" if wall_aspect is None else "shade"

    # A wall faces a direction; it gets sun when the sun is roughly
    # in front of it (within ~90 degrees of the wall's aspect)
    diff = abs(solar_azimuth - wall_aspect)
    if diff > 180:
        diff = 360 - diff

    if diff <= 90:
        return "sun"
    return "shade"


def get_hourly_exposure(
    lat: float,
    lon: float,
    wall_aspect: float | None,
    target_date: date | None = None,
) -> list[dict]:
    """Get sun/shade status for each climbing hour (6am-8pm).

    Returns list of {"hour": int, "exposure": "sun"|"shade"|"unknown",
                      "solar_azimuth": float, "solar_altitude": float}
    """
    if target_date is None:
        target_date = date.today()

    results = []
    for hour in range(6, 21):
        dt = datetime(target_date.year, target_date.month, target_date.day,
                      hour, 0, 0, tzinfo=timezone.utc)
        pos = solar_position(lat, lon, dt)
        exposure = wall_sun_exposure(wall_aspect, pos["azimuth"], pos["altitude"])
        results.append({
            "hour": hour,
            "exposure": exposure,
            "solar_azimuth": pos["azimuth"],
            "solar_altitude": pos["altitude"],
        })
    return results


ASPECT_MAP = {
    "N": 0, "NNE": 22.5, "NE": 45, "ENE": 67.5,
    "E": 90, "ESE": 112.5, "SE": 135, "SSE": 157.5,
    "S": 180, "SSW": 202.5, "SW": 225, "WSW": 247.5,
    "W": 270, "WNW": 292.5, "NW": 315, "NNW": 337.5,
}


def parse_aspect(text: str | None) -> float | None:
    """Convert a compass direction string to degrees. Returns None if unparseable."""
    if not text:
        return None
    text = text.strip().upper()
    if text in ASPECT_MAP:
        return ASPECT_MAP[text]
    try:
        return float(text)
    except ValueError:
        return None

"""Route recommendation engine.

Given weather conditions and user preferences, scores and ranks routes
accounting for conditions, grade, quality, and proximity.
"""

from datetime import date

from app.services.sun import get_hourly_exposure, parse_aspect
from app.services.weather import classify_conditions


def score_route(
    route: dict,
    condition: str,
    preferred_grade: str | None = None,
) -> float:
    """Score a single route based on conditions and preferences.

    Higher score = better recommendation.
    Factors: rating (quality), grade match, condition suitability.
    """
    score = 0.0

    # Quality: star rating (0-4) contributes up to 40 points
    rating = route.get("rating", 0) or 0
    score += rating * 10

    # Grade match: if user specified a preferred grade, boost exact/close matches
    if preferred_grade and route.get("yds_grade"):
        grade = route["yds_grade"]
        if grade == preferred_grade:
            score += 30  # exact match
        elif _grades_close(grade, preferred_grade):
            score += 15  # within 1-2 grades

    # Condition suitability
    sun_hours = route.get("sun_hours", 0)
    shade_hours = route.get("shade_hours", 0)
    total_hours = sun_hours + shade_hours if (sun_hours + shade_hours) > 0 else 1
    sun_ratio = sun_hours / total_hours

    if condition == "hot_sunny":
        # Prefer shade
        score += (1 - sun_ratio) * 20
        # Bonus for overhangs (rain-protected, usually shady)
        if "overhang" in route.get("characteristics", "").lower():
            score += 10
    elif condition == "cold_sunny":
        # Prefer sun
        score += sun_ratio * 20
    elif condition == "rainy":
        # Prefer overhangs and steep routes
        chars = route.get("characteristics", "").lower()
        if "overhang" in chars or "roof" in chars or "steep" in chars:
            score += 25
        else:
            score -= 10
    else:
        # Neutral: just grade + quality matter
        score += 10

    return round(score, 1)


def _grades_close(grade1: str, grade2: str) -> bool:
    """Check if two YDS grades are within ~2 sub-grades of each other."""
    order = _yds_order()
    i1 = order.get(grade1.strip())
    i2 = order.get(grade2.strip())
    if i1 is None or i2 is None:
        return False
    return abs(i1 - i2) <= 2


def _yds_order() -> dict[str, int]:
    """Return a dict mapping YDS grade strings to ordinal positions."""
    grades = [
        "5.0", "5.1", "5.2", "5.3", "5.4", "5.5", "5.6", "5.7", "5.8",
        "5.9", "5.9+",
        "5.10a", "5.10b", "5.10c", "5.10d", "5.10",
        "5.11a", "5.11b", "5.11c", "5.11d", "5.11",
        "5.12a", "5.12b", "5.12c", "5.12d", "5.12",
        "5.13a", "5.13b", "5.13c", "5.13d", "5.13",
        "5.14a", "5.14b", "5.14c", "5.14d", "5.14",
        "5.15a", "5.15b", "5.15c", "5.15d", "5.15",
    ]
    return {g: i for i, g in enumerate(grades)}


def recommend_routes(
    routes: list[dict],
    condition: str,
    preferred_grade: str | None = None,
    limit: int = 20,
) -> list[dict]:
    """Score and rank routes, returning the top recommendations.

    Each route dict should have: name, rating, yds_grade, latitude, longitude,
    and optionally sun_hours, shade_hours, characteristics.
    """
    for r in routes:
        r["score"] = score_route(r, condition, preferred_grade)

    # Sort by score desc, then rating desc, then grade
    ranked = sorted(routes, key=lambda r: (-r["score"], -(r.get("rating") or 0)))
    return ranked[:limit]


def enrich_with_sun_data(
    routes: list[dict],
    target_date: date | None = None,
) -> list[dict]:
    """Add sun/shade hour counts to each route based on wall aspect and GPS."""
    for r in routes:
        lat = r.get("latitude")
        lon = r.get("longitude")
        aspect = parse_aspect(r.get("wall_aspect"))

        if lat is None or lon is None:
            r["sun_hours"] = 0
            r["shade_hours"] = 0
            continue

        exposure = get_hourly_exposure(lat, lon, aspect, target_date)
        r["sun_hours"] = sum(1 for h in exposure if h["exposure"] == "sun")
        r["shade_hours"] = sum(1 for h in exposure if h["exposure"] == "shade")
        r["hourly_exposure"] = exposure

    return routes

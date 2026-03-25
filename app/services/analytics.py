"""Analytics service for crag summaries and route statistics.

Provides detailed analysis of routes by grade, quality, characteristics,
and sun exposure for crags.
"""

from datetime import date
from collections import defaultdict

from app.services.sun import get_hourly_exposure, parse_aspect


# Route characteristics keywords to extract from additional_info
CHARACTERISTICS_KEYWORDS = {
    "overhang": ["overhang", "roof"],
    "slab": ["slab", "face"],
    "crack": ["crack", "finger", "fist", "hand"],
    "chimney": ["chimney"],
    "dihedral": ["dihedral"],
    "jug": ["jug", "juggy"],
    "pockets": ["pocket"],
    "sloper": ["sloper"],
}


def parse_route_characteristics(additional_info: str) -> list[str]:
    """Extract route characteristics from additional_info field.

    Returns list of characteristic keywords found.
    """
    if not additional_info:
        return []

    info_lower = additional_info.lower()
    characteristics = []

    for char_type, keywords in CHARACTERISTICS_KEYWORDS.items():
        for keyword in keywords:
            if keyword in info_lower:
                characteristics.append(char_type)
                break  # Only add each type once

    return characteristics


def analyze_crag(
    crag_name: str,
    routes: list[dict],
    target_date: date | None = None,
) -> dict:
    """Analyze a crag and return comprehensive statistics.

    Returns:
    {
        "crag_name": str,
        "total_routes": int,
        "by_grade": {
            "5.10a": 5,
            "5.10b": 3,
            ...
        },
        "by_quality": {
            "0": 2,
            "1": 5,
            "2": 10,
            "3": 15,
            "4": 3,
        },
        "by_characteristic": {
            "overhang": 8,
            "slab": 12,
            "crack": 5,
            ...
        },
        "sun_exposure_by_hour": {
            "6": {"sun_count": 3, "shade_count": 2, "sun_ratio": 0.6},
            "7": {"sun_count": 5, "shade_count": 0, "sun_ratio": 1.0},
            ...
        },
        "routes": [
            {
                "mp_id": str,
                "name": str,
                "grade": str,
                "rating": float,
                "characteristics": list[str],
                "sun_hours": int,
                "shade_hours": int,
                "hourly_exposure": list[dict],
            },
            ...
        ]
    }
    """
    if target_date is None:
        target_date = date.today()

    grades_count = defaultdict(int)
    quality_count = defaultdict(int)
    characteristics_count = defaultdict(int)
    sun_exposure_by_hour = defaultdict(lambda: {"sun": 0, "shade": 0, "total": 0})

    enriched_routes = []

    for route in routes:
        # Grade analysis
        grade = route.get("yds_grade") or "Unknown"
        grades_count[grade] += 1

        # Quality analysis (0-4 stars, round to nearest integer)
        rating = route.get("rating", 0) or 0
        quality_bucket = str(int(round(rating)))
        quality_count[quality_bucket] += 1

        # Characteristics analysis
        chars = parse_route_characteristics(route.get("additional_info", ""))
        for char in chars:
            characteristics_count[char] += 1

        # Sun exposure analysis
        lat = route.get("latitude")
        lon = route.get("longitude")
        aspect = parse_aspect(route.get("wall_aspect"))

        sun_hours = 0
        shade_hours = 0
        hourly_exposure = []

        if lat is not None and lon is not None:
            hourly_exposure = get_hourly_exposure(lat, lon, aspect, target_date)
            for hour_data in hourly_exposure:
                hour = hour_data["hour"]
                exposure = hour_data["exposure"]

                sun_exposure_by_hour[hour]["total"] += 1
                if exposure == "sun":
                    sun_exposure_by_hour[hour]["sun"] += 1
                    sun_hours += 1
                else:
                    sun_exposure_by_hour[hour]["shade"] += 1
                    shade_hours += 1

        enriched_routes.append({
            "mp_id": route.get("mp_id"),
            "name": route.get("name"),
            "grade": grade,
            "rating": rating,
            "characteristics": chars,
            "sun_hours": sun_hours,
            "shade_hours": shade_hours,
            "hourly_exposure": hourly_exposure,
        })

    # Calculate sun ratios
    sun_exp_summary = {}
    for hour in sorted(sun_exposure_by_hour.keys()):
        data = sun_exposure_by_hour[hour]
        total = data["total"]
        sun_count = data["sun"]
        shade_count = data["shade"]
        sun_ratio = sun_count / total if total > 0 else 0
        sun_exp_summary[str(hour)] = {
            "sun_count": sun_count,
            "shade_count": shade_count,
            "sun_ratio": round(sun_ratio, 2),
        }

    return {
        "crag_name": crag_name,
        "total_routes": len(routes),
        "by_grade": dict(sorted(grades_count.items())),
        "by_quality": dict(sorted(quality_count.items())),
        "by_characteristic": dict(sorted(characteristics_count.items())),
        "sun_exposure_by_hour": sun_exp_summary,
        "routes": enriched_routes,
    }


def compare_crags(crag_analyses: list[dict]) -> dict:
    """Compare multiple crag analyses.

    Returns a summary comparing grade distributions, quality distributions,
    and characteristic distributions across crags.
    """
    if not crag_analyses:
        return {"error": "No crag analyses provided"}

    all_grades = set()
    all_chars = set()

    for analysis in crag_analyses:
        all_grades.update(analysis["by_grade"].keys())
        all_chars.update(analysis["by_characteristic"].keys())

    grade_comparison = {}
    for grade in sorted(all_grades):
        grade_comparison[grade] = {
            crag["crag_name"]: crag["by_grade"].get(grade, 0)
            for crag in crag_analyses
        }

    char_comparison = {}
    for char in sorted(all_chars):
        char_comparison[char] = {
            crag["crag_name"]: crag["by_characteristic"].get(char, 0)
            for crag in crag_analyses
        }

    return {
        "crags": [c["crag_name"] for c in crag_analyses],
        "grade_comparison": grade_comparison,
        "characteristic_comparison": char_comparison,
        "avg_quality_by_crag": {
            c["crag_name"]: (
                sum(
                    int(q) * count
                    for q, count in c["by_quality"].items()
                ) / c["total_routes"]
                if c["total_routes"] > 0
                else 0
            )
            for c in crag_analyses
        },
    }


def get_weather_adjusted_recommendations(
    crag_analysis: dict,
    condition: str,
    preferred_grade: str | None = None,
    limit: int = 20,
) -> list[dict]:
    """Get route recommendations from crag analysis based on weather conditions.

    Filters and ranks routes from the crag analysis based on:
    1. Weather condition suitability (sun/shade preferences)
    2. Grade preference
    3. Quality (star rating)
    4. Characteristics suitability

    Args:
        crag_analysis: Result from analyze_crag()
        condition: "hot_sunny", "cold_sunny", "rainy", or "neutral"
        preferred_grade: Target grade (e.g. "5.10a")
        limit: Max routes to return

    Returns:
        Ranked list of route dicts with scores
    """
    routes = crag_analysis["routes"]
    scored_routes = []

    grade_order = _yds_order()

    for route in routes:
        score = 0

        # Quality score (0-40 points)
        rating = route.get("rating", 0) or 0
        score += rating * 10

        # Grade match (0-30 points)
        if preferred_grade and route.get("grade"):
            grade = route["grade"]
            g1_idx = grade_order.get(grade.strip())
            g2_idx = grade_order.get(preferred_grade.strip())
            if g1_idx is not None and g2_idx is not None:
                if g1_idx == g2_idx:
                    score += 30  # exact match
                elif abs(g1_idx - g2_idx) <= 2:
                    score += 15  # within 1-2 grades

        # Condition suitability (0-25 points)
        sun_hours = route.get("sun_hours", 0)
        shade_hours = route.get("shade_hours", 0)
        total_hours = sun_hours + shade_hours if (sun_hours + shade_hours) > 0 else 1
        sun_ratio = sun_hours / total_hours

        if condition == "hot_sunny":
            # Prefer shade
            score += (1 - sun_ratio) * 20
            # Bonus for overhangs
            if "overhang" in route.get("characteristics", []):
                score += 10
        elif condition == "cold_sunny":
            # Prefer sun
            score += sun_ratio * 20
        elif condition == "rainy":
            # Prefer overhangs and steep routes
            chars = route.get("characteristics", [])
            if "overhang" in chars:
                score += 25
            else:
                score -= 10
        else:
            # Neutral condition
            score += 10

        route_copy = dict(route)
        route_copy["score"] = round(score, 1)
        scored_routes.append(route_copy)

    # Sort by score, then rating, then grade
    ranked = sorted(
        scored_routes,
        key=lambda r: (-r["score"], -(r.get("rating") or 0))
    )

    return ranked[:limit]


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

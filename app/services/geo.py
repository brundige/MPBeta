"""Geospatial utilities: distance calculations and proximity sorting."""

import math


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance in miles between two GPS coordinates."""
    R = 3958.8  # Earth radius in miles
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def sort_by_proximity(
    routes: list[dict],
    start_lat: float,
    start_lon: float,
) -> list[dict]:
    """Sort routes by distance from a starting point. Adds 'distance_mi' to each."""
    for r in routes:
        lat = r.get("latitude")
        lon = r.get("longitude")
        if lat is not None and lon is not None:
            r["distance_mi"] = round(haversine(start_lat, start_lon, lat, lon), 2)
        else:
            r["distance_mi"] = float("inf")
    return sorted(routes, key=lambda r: r["distance_mi"])


def nearest_neighbor_order(routes: list[dict], start_lat: float, start_lon: float) -> list[dict]:
    """Order routes using nearest-neighbor to minimize total travel distance.

    Simple greedy approach: always go to the closest unvisited route next.
    """
    if not routes:
        return []

    remaining = list(routes)
    ordered = []
    current_lat, current_lon = start_lat, start_lon

    while remaining:
        best_idx = 0
        best_dist = float("inf")
        for i, r in enumerate(remaining):
            lat = r.get("latitude")
            lon = r.get("longitude")
            if lat is None or lon is None:
                continue
            d = haversine(current_lat, current_lon, lat, lon)
            if d < best_dist:
                best_dist = d
                best_idx = i

        chosen = remaining.pop(best_idx)
        chosen["distance_mi"] = round(best_dist, 2)
        ordered.append(chosen)
        if chosen.get("latitude") and chosen.get("longitude"):
            current_lat = chosen["latitude"]
            current_lon = chosen["longitude"]

    return ordered

"""Day planner router.

Given a destination area, user grade preference, and date, produces
a ranked and ordered route plan accounting for weather, sun exposure,
grade, quality, and proximity.
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.database import Area, Grade, GradeSystem, Route, route_types
from app.services.geo import nearest_neighbor_order
from app.services.recommend import enrich_with_sun_data, recommend_routes
from app.services.weather import classify_conditions, get_forecast

router = APIRouter(prefix="/planner", tags=["planner"])


@router.get("/recommend")
async def get_recommendations(
    area_id: str = Query(..., description="MP area ID to plan for"),
    grade: str | None = Query(None, description="Preferred YDS grade (e.g. 5.10a)"),
    route_type: str | None = Query(None, description="Filter by type: Sport, Trad, Boulder, etc."),
    target_date: date | None = Query(None, description="Date to plan for (default: today)"),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Get route recommendations for an area based on conditions.

    Fetches weather, calculates sun exposure, scores routes by condition
    suitability + grade preference + quality, then returns ranked list.
    """
    # Get the area and its GPS for weather
    area = await db.get(Area, area_id)
    if not area:
        raise HTTPException(status_code=404, detail="Area not found")

    # Collect all routes under this area (including sub-areas)
    area_ids = await _get_all_child_area_ids(db, area_id)
    area_ids.append(area_id)

    q = (
        select(Route)
        .options(selectinload(Route.grades))
        .where(Route.area_id.in_(area_ids))
    )
    if route_type:
        q = q.where(
            Route.mp_id.in_(
                select(route_types.c.route_id).where(route_types.c.route_type == route_type)
            )
        )
    result = await db.execute(q)
    db_routes = result.scalars().all()

    if not db_routes:
        return {"routes": [], "weather": None, "condition": "neutral"}

    # Build route dicts
    routes = []
    for r in db_routes:
        yds_grade = None
        for g in r.grades:
            if g.system == GradeSystem.yds:
                yds_grade = g.value
                break
        routes.append({
            "mp_id": r.mp_id,
            "name": r.name,
            "url": r.url,
            "rating": r.rating,
            "yds_grade": yds_grade,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "area_id": r.area_id,
            "additional_info": r.additional_info or "",
            "height_value": r.height_value,
            "height_unit": r.height_unit,
            "wall_aspect": None,  # will be populated when we add characteristics
            "characteristics": r.additional_info or "",
        })

    # Weather
    weather_lat = area.latitude
    weather_lon = area.longitude
    if weather_lat is None or weather_lon is None:
        # Fall back to first route with coords
        for r in routes:
            if r["latitude"] and r["longitude"]:
                weather_lat = r["latitude"]
                weather_lon = r["longitude"]
                break

    weather = None
    condition = "neutral"
    if weather_lat is not None and weather_lon is not None:
        weather = await get_forecast(weather_lat, weather_lon, target_date)
        if weather:
            condition = classify_conditions(weather["summary"])

    # Sun exposure
    enrich_with_sun_data(routes, target_date)

    # Score and rank
    ranked = recommend_routes(routes, condition, grade, limit=limit)

    return {
        "area": area.name,
        "date": (target_date or date.today()).isoformat(),
        "condition": condition,
        "weather_summary": weather["summary"] if weather else None,
        "total_routes_in_area": len(routes),
        "routes": [
            {
                "mp_id": r["mp_id"],
                "name": r["name"],
                "url": r["url"],
                "yds_grade": r["yds_grade"],
                "rating": r["rating"],
                "score": r["score"],
                "sun_hours": r["sun_hours"],
                "shade_hours": r["shade_hours"],
                "distance_mi": r.get("distance_mi"),
            }
            for r in ranked
        ],
    }


@router.get("/dayplan")
async def get_day_plan(
    area_id: str = Query(..., description="MP area ID to plan for"),
    grade: str | None = Query(None, description="Preferred YDS grade"),
    route_type: str | None = Query(None, description="Filter by type"),
    target_date: date | None = Query(None, description="Date to plan for"),
    limit: int = Query(10, ge=1, le=30, description="Max routes in the plan"),
    db: AsyncSession = Depends(get_db),
):
    """Generate an ordered day plan that minimizes travel between routes.

    First selects the best routes via the recommendation engine, then
    orders them by proximity (nearest-neighbor) to minimize driving/hiking.
    """
    # Get recommendations first
    rec = await get_recommendations(
        area_id=area_id,
        grade=grade,
        route_type=route_type,
        target_date=target_date,
        limit=limit,
        db=db,
    )

    plan_routes = rec["routes"]

    # Order by proximity using nearest-neighbor
    # Start from the first route (highest scored)
    if plan_routes and plan_routes[0].get("latitude") is not None:
        start_lat = plan_routes[0]["latitude"]
        start_lon = plan_routes[0]["longitude"]
    else:
        # Fall back to area center
        area = await db.get(Area, area_id)
        start_lat = area.latitude or 0
        start_lon = area.longitude or 0

    # Re-enrich with lat/lon for ordering
    for pr, full in zip(plan_routes, rec["routes"]):
        pr["latitude"] = full.get("latitude")
        pr["longitude"] = full.get("longitude")

    # Need lat/lon on plan routes for ordering - fetch from DB
    route_ids = [r["mp_id"] for r in plan_routes]
    if route_ids:
        result = await db.execute(
            select(Route.mp_id, Route.latitude, Route.longitude)
            .where(Route.mp_id.in_(route_ids))
        )
        coords = {r[0]: (r[1], r[2]) for r in result.all()}
        for r in plan_routes:
            lat, lon = coords.get(r["mp_id"], (None, None))
            r["latitude"] = lat
            r["longitude"] = lon

    ordered = nearest_neighbor_order(plan_routes, start_lat, start_lon)

    # Calculate total travel distance
    total_distance = sum(r.get("distance_mi", 0) for r in ordered)

    return {
        "area": rec["area"],
        "date": rec["date"],
        "condition": rec["condition"],
        "weather_summary": rec["weather_summary"],
        "total_travel_miles": round(total_distance, 2),
        "plan": [
            {
                "order": i + 1,
                "mp_id": r["mp_id"],
                "name": r["name"],
                "yds_grade": r.get("yds_grade"),
                "rating": r.get("rating"),
                "score": r.get("score"),
                "travel_miles": r.get("distance_mi", 0),
                "sun_hours": r.get("sun_hours"),
                "shade_hours": r.get("shade_hours"),
            }
            for i, r in enumerate(ordered)
        ],
    }


async def _get_all_child_area_ids(db: AsyncSession, parent_id: str) -> list[str]:
    """Recursively get all descendant area IDs."""
    result = await db.execute(
        select(Area.mp_id).where(Area.parent_id == parent_id)
    )
    child_ids = [r[0] for r in result.all()]
    all_ids = list(child_ids)
    for cid in child_ids:
        all_ids.extend(await _get_all_child_area_ids(db, cid))
    return all_ids

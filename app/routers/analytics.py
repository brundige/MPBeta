"""Analytics router for crag summaries and route statistics.

Provides endpoints for:
- Crag analysis (routes by grade, quality, characteristics)
- Sun exposure analysis by time of day
- Weather-adjusted route recommendations
- Multi-crag comparison
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.database import Area, Grade, GradeSystem, Route, route_types
from app.services.analytics import (
    analyze_crag,
    compare_crags,
    get_weather_adjusted_recommendations,
    parse_route_characteristics,
)
from app.services.weather import classify_conditions, get_forecast

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/crag/summary")
async def get_crag_summary(
    area_id: str = Query(..., description="MP area ID (crag) to analyze"),
    target_date: date | None = Query(None, description="Date for sun analysis"),
    db: AsyncSession = Depends(get_db),
):
    """Get comprehensive analysis of a crag.

    Returns statistics on:
    - Route counts by grade
    - Route counts by quality (stars)
    - Route characteristics (overhang, slab, crack, etc)
    - Sun exposure by hour of day
    - Detailed per-route analysis
    """
    area = await db.get(Area, area_id)
    if not area:
        raise HTTPException(status_code=404, detail="Area not found")

    # Get all routes in this area (not recursive - just direct children)
    result = await db.execute(
        select(Route)
        .options(selectinload(Route.grades))
        .where(Route.area_id == area_id)
    )
    db_routes = result.scalars().all()

    if not db_routes:
        return {
            "crag_name": area.name,
            "total_routes": 0,
            "by_grade": {},
            "by_quality": {},
            "by_characteristic": {},
            "sun_exposure_by_hour": {},
            "routes": [],
        }

    # Convert to route dicts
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
            "additional_info": r.additional_info or "",
            "wall_aspect": None,  # TODO: parse from additional_info
        })

    analysis = analyze_crag(area.name, routes, target_date)
    return analysis


@router.get("/crag/compare")
async def compare_multiple_crags(
    area_ids: list[str] = Query(..., description="MP area IDs to compare"),
    target_date: date | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Compare statistics across multiple crags.

    Returns side-by-side comparison of:
    - Grade distributions
    - Quality distributions
    - Characteristic distributions
    - Average quality ratings
    """
    analyses = []

    for area_id in area_ids:
        area = await db.get(Area, area_id)
        if not area:
            continue

        result = await db.execute(
            select(Route)
            .options(selectinload(Route.grades))
            .where(Route.area_id == area_id)
        )
        db_routes = result.scalars().all()

        if db_routes:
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
                    "rating": r.rating,
                    "yds_grade": yds_grade,
                    "latitude": r.latitude,
                    "longitude": r.longitude,
                    "additional_info": r.additional_info or "",
                })

            analysis = analyze_crag(area.name, routes, target_date)
            analyses.append(analysis)

    if not analyses:
        raise HTTPException(status_code=404, detail="No areas found")

    # Build comparison
    from app.services.analytics import compare_crags as _compare
    comparison = _compare(analyses)

    return {
        "analyses": analyses,
        "comparison": comparison,
    }


@router.get("/crag/weather-adjusted")
async def get_weather_adjusted_routes(
    area_id: str = Query(..., description="MP area ID"),
    grade: str | None = Query(None, description="Preferred YDS grade"),
    target_date: date | None = Query(None, description="Date for weather and sun"),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Get crag summary with weather-adjusted route rankings.

    Combines crag analysis with weather conditions to recommend routes
    that are suitable for the day's conditions.

    Considers:
    - Temperature (hot/cold)
    - Precipitation (rainy/dry)
    - Cloud cover (sunny/overcast)
    - Route shade exposure
    - Route characteristics (overhangs for rain, etc)
    """
    area = await db.get(Area, area_id)
    if not area:
        raise HTTPException(status_code=404, detail="Area not found")

    # Get forecast if coords available
    weather = None
    condition = "neutral"
    if area.latitude is not None and area.longitude is not None:
        weather = await get_forecast(area.latitude, area.longitude, target_date)
        if weather:
            condition = classify_conditions(weather["summary"])

    # Get all child areas recursively, then fetch routes
    area_ids = await _get_all_child_area_ids(db, area_id)
    area_ids.append(area_id)

    # Get crag analysis
    result = await db.execute(
        select(Route)
        .options(selectinload(Route.grades))
        .where(Route.area_id.in_(area_ids))
    )
    db_routes = result.scalars().all()

    if not db_routes:
        return {
            "area": area.name,
            "date": (target_date or date.today()).isoformat(),
            "condition": condition,
            "weather_summary": weather["summary"] if weather else None,
            "total_routes": 0,
            "recommended": [],
        }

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
            "additional_info": r.additional_info or "",
        })

    # Analyze crag and get weather-adjusted recommendations
    analysis = analyze_crag(area.name, routes, target_date)
    recommended = get_weather_adjusted_recommendations(
        analysis,
        condition,
        grade,
        limit,
    )

    return {
        "area": area.name,
        "date": (target_date or date.today()).isoformat(),
        "condition": condition,
        "weather_summary": weather["summary"] if weather else None,
        "total_routes_in_area": analysis["total_routes"],
        "summary": {
            "by_grade": analysis["by_grade"],
            "by_quality": analysis["by_quality"],
            "by_characteristic": analysis["by_characteristic"],
        },
        "recommended": [
            {
                "mp_id": r["mp_id"],
                "name": r["name"],
                "url": r.get("url"),
                "grade": r["grade"],
                "rating": r["rating"],
                "characteristics": r["characteristics"],
                "sun_hours": r["sun_hours"],
                "shade_hours": r["shade_hours"],
                "score": r["score"],
            }
            for r in recommended
        ],
    }


@router.get("/characteristics/by-route")
async def get_route_characteristics(
    route_id: str = Query(..., description="MP route ID"),
    db: AsyncSession = Depends(get_db),
):
    """Get parsed characteristics for a specific route.

    Extracts and identifies route features like:
    - Overhang / Roof
    - Slab / Face
    - Crack (finger, fist, hand)
    - Chimney
    - Dihedral
    - Jug
    - Pockets
    - Sloper
    """
    route = await db.get(Route, route_id)
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")

    characteristics = parse_route_characteristics(route.additional_info or "")

    return {
        "mp_id": route.mp_id,
        "name": route.name,
        "characteristics": characteristics,
        "raw_info": route.additional_info,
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


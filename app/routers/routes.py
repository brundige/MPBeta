from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.database import Route
from app.models.schemas import AreaSummary, RouteDetail, RouteListItem
from app.services.search import get_breadcrumb

router = APIRouter(prefix="/routes", tags=["routes"])


@router.get("", response_model=list[RouteListItem])
async def list_routes(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """List routes ordered by popularity."""
    result = await db.execute(
        select(Route)
        .options(selectinload(Route.grades))
        .order_by(Route.popularity.desc())
        .limit(limit)
        .offset(offset)
    )
    routes = result.scalars().all()
    return [
        RouteListItem(
            mp_id=r.mp_id,
            name=r.name,
            url=r.url,
            popularity=r.popularity,
            rating=r.rating,
            additional_info=r.additional_info,
            height_value=r.height_value,
            height_unit=r.height_unit,
            latitude=r.latitude,
            longitude=r.longitude,
            grades=[{"system": g.system.value, "value": g.value} for g in r.grades],
            types=[],
        )
        for r in routes
    ]


@router.get("/{mp_id}", response_model=RouteDetail)
async def get_route(mp_id: str, db: AsyncSession = Depends(get_db)):
    """Get detailed info for a specific route."""
    result = await db.execute(
        select(Route)
        .options(selectinload(Route.grades))
        .where(Route.mp_id == mp_id)
    )
    route = result.scalar_one_or_none()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")

    breadcrumb = await get_breadcrumb(db, route.area_id)

    return RouteDetail(
        mp_id=route.mp_id,
        name=route.name,
        url=route.url,
        popularity=route.popularity,
        rating=route.rating,
        additional_info=route.additional_info,
        height_value=route.height_value,
        height_unit=route.height_unit,
        latitude=route.latitude,
        longitude=route.longitude,
        grades=[{"system": g.system.value, "value": g.value} for g in route.grades],
        types=[],
        area_id=route.area_id,
        breadcrumb=[
            AreaSummary(mp_id=a.mp_id, name=a.name, url=a.url)
            for a in breadcrumb
        ],
    )

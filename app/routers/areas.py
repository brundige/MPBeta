from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.database import Area, Route
from app.models.schemas import AreaDetail, AreaListItem, AreaSummary, RouteListItem
from app.services.search import get_breadcrumb

router = APIRouter(prefix="/areas", tags=["areas"])


@router.get("", response_model=list[AreaListItem])
async def list_areas(
    parent_id: str | None = Query(None, description="Filter by parent area ID"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """List areas, optionally filtered by parent."""
    q = select(Area).order_by(Area.popularity.desc()).limit(limit).offset(offset)
    if parent_id is not None:
        q = q.where(Area.parent_id == parent_id)
    else:
        q = q.where(Area.parent_id.is_(None))
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{mp_id}", response_model=AreaDetail)
async def get_area(mp_id: str, db: AsyncSession = Depends(get_db)):
    """Get detailed info for a specific area."""
    area = await db.execute(
        select(Area)
        .options(
            selectinload(Area.sub_areas),
            selectinload(Area.routes).selectinload(Route.grades),
            selectinload(Area.popular_routes).selectinload(Route.grades),
        )
        .where(Area.mp_id == mp_id)
    )
    area = area.scalar_one_or_none()
    if not area:
        raise HTTPException(status_code=404, detail="Area not found")

    breadcrumb = await get_breadcrumb(db, area.parent_id)

    return AreaDetail(
        mp_id=area.mp_id,
        name=area.name,
        url=area.url,
        popularity=area.popularity,
        latitude=area.latitude,
        longitude=area.longitude,
        boulder_count=area.boulder_count,
        toprope_count=area.toprope_count,
        sport_count=area.sport_count,
        trad_count=area.trad_count,
        parent_id=area.parent_id,
        sub_areas=[
            AreaSummary(mp_id=sa.mp_id, name=sa.name, url=sa.url)
            for sa in sorted(area.sub_areas, key=lambda a: a.popularity or 0, reverse=True)
        ],
        routes=[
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
            for r in sorted(area.routes, key=lambda r: r.popularity or 0, reverse=True)
        ],
        popular_routes=[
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
            for r in area.popular_routes
        ],
        breadcrumb=[
            AreaSummary(mp_id=a.mp_id, name=a.name, url=a.url)
            for a in breadcrumb
        ],
    )


@router.get("/{mp_id}/children", response_model=list[AreaListItem])
async def get_sub_areas(mp_id: str, db: AsyncSession = Depends(get_db)):
    """Get all immediate child areas of an area."""
    result = await db.execute(
        select(Area)
        .where(Area.parent_id == mp_id)
        .order_by(Area.popularity.desc())
    )
    return result.scalars().all()


@router.get("/{mp_id}/routes", response_model=list[RouteListItem])
async def get_area_routes(
    mp_id: str,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """Get routes in a specific area."""
    result = await db.execute(
        select(Route)
        .options(selectinload(Route.grades))
        .where(Route.area_id == mp_id)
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

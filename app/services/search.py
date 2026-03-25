"""Search service mirroring MountainProjectDataSearch.cs."""

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.database import Area, Grade, Route


async def search(
    db: AsyncSession,
    query: str,
    only_areas: bool = False,
    only_routes: bool = False,
    location: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    """Search for areas and routes by name.

    Matching priority (mirrors the C# 7-tier system):
    1. Exact case-sensitive name match
    2. Exact case-insensitive name match
    3. Contains match, ordered by popularity
    """
    query_lower = query.lower().strip()
    results = {"areas": [], "routes": [], "total": 0}

    if not only_routes:
        area_q = (
            select(Area)
            .where(
                or_(
                    func.lower(Area.name) == query_lower,
                    Area.name_for_match.contains(query_lower),
                )
            )
            .order_by(Area.popularity.desc())
            .limit(limit)
            .offset(offset)
        )

        if location:
            # Filter by location: find parent areas matching the location name
            location_lower = location.lower()
            parent_area = await db.execute(
                select(Area.mp_id).where(
                    Area.name_for_match.contains(location_lower)
                )
            )
            parent_ids = [r[0] for r in parent_area.fetchall()]
            if parent_ids:
                area_q = area_q.where(Area.parent_id.in_(parent_ids))

        area_result = await db.execute(area_q)
        results["areas"] = list(area_result.scalars().all())

    if not only_areas:
        route_q = (
            select(Route)
            .options(selectinload(Route.grades))
            .where(
                or_(
                    func.lower(Route.name) == query_lower,
                    Route.name_for_match.contains(query_lower),
                )
            )
            .order_by(Route.popularity.desc())
            .limit(limit)
            .offset(offset)
        )

        if location:
            location_lower = location.lower()
            parent_area = await db.execute(
                select(Area.mp_id).where(
                    Area.name_for_match.contains(location_lower)
                )
            )
            parent_ids = [r[0] for r in parent_area.fetchall()]
            if parent_ids:
                route_q = route_q.where(Route.area_id.in_(parent_ids))

        route_result = await db.execute(route_q)
        results["routes"] = list(route_result.scalars().all())

    results["total"] = len(results["areas"]) + len(results["routes"])
    return results


async def get_breadcrumb(db: AsyncSession, area_id: str | None) -> list[Area]:
    """Walk up the parent chain to build a breadcrumb."""
    crumbs = []
    current_id = area_id
    seen = set()
    while current_id and current_id not in seen:
        seen.add(current_id)
        area = await db.get(Area, current_id)
        if not area:
            break
        crumbs.append(area)
        current_id = area.parent_id
    crumbs.reverse()
    return crumbs

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.schemas import AreaListItem, RouteListItem, SearchResult
from app.services.search import search

router = APIRouter(prefix="/search", tags=["search"])


@router.get("", response_model=SearchResult)
async def search_endpoint(
    q: str = Query(..., min_length=1, description="Search query"),
    type: str | None = Query(None, description="Filter: 'area' or 'route'"),
    location: str | None = Query(None, description="Filter by location name"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """Search for areas and routes by name.

    Supports optional filters:
    - type: 'area' or 'route' to limit results
    - location: filter results within a named location
    """
    results = await search(
        db=db,
        query=q,
        only_areas=(type == "area"),
        only_routes=(type == "route"),
        location=location,
        limit=limit,
        offset=offset,
    )

    return SearchResult(
        areas=[AreaListItem.model_validate(a) for a in results["areas"]],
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
            for r in results["routes"]
        ],
        total=results["total"],
    )

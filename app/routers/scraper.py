import asyncio

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import ScrapeStatus
from app.scrapers.builder import (
    build_full_db,
    build_incremental,
    build_single_area,
    scrape_state,
)

router = APIRouter(prefix="/scraper", tags=["scraper"])


@router.get("/status", response_model=ScrapeStatus)
async def get_scrape_status():
    """Get the current status of the scraper."""
    return ScrapeStatus(
        running=scrape_state.running,
        areas_scraped=scrape_state.areas_scraped,
        routes_scraped=scrape_state.routes_scraped,
        current_target=scrape_state.current_target,
        errors=scrape_state.errors[-20:],  # last 20 errors
    )


@router.post("/build")
async def start_full_build(
    max_depth: int | None = Query(None, description="Max recursion depth"),
):
    """Start a full database build from All Locations. Runs in background."""
    if scrape_state.running:
        raise HTTPException(status_code=409, detail="Scraper is already running")

    asyncio.create_task(build_full_db(max_depth=max_depth))
    return {"message": "Full build started", "status": "running"}


@router.post("/build/area")
async def start_area_build(
    url: str = Query(..., description="Mountain Project area URL"),
    max_depth: int | None = Query(None, description="Max recursion depth"),
):
    """Scrape a single area and its children. Runs in background."""
    if scrape_state.running:
        raise HTTPException(status_code=409, detail="Scraper is already running")

    asyncio.create_task(build_single_area(url, max_depth=max_depth))
    return {"message": f"Area build started for {url}", "status": "running"}


@router.post("/build/incremental")
async def start_incremental_build(
    area_id: str = Query(..., description="Area ID to check for new items"),
):
    """Incremental build using RSS feed for new items."""
    if scrape_state.running:
        raise HTTPException(status_code=409, detail="Scraper is already running")

    asyncio.create_task(build_incremental(area_id))
    return {"message": f"Incremental build started for area {area_id}", "status": "running"}


@router.post("/cancel")
async def cancel_scrape():
    """Cancel the currently running scrape."""
    if not scrape_state.running:
        raise HTTPException(status_code=409, detail="Scraper is not running")

    scrape_state.cancel()
    return {"message": "Cancel signal sent"}

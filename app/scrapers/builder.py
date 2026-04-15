"""Database builder that scrapes Mountain Project and populates the DB.

Mirrors MountainProjectDBBuilder/Program.cs.
"""

import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import async_session
from app.models.database import Area, Grade, Route, area_popular_routes, route_types
from app.scrapers.http_client import fetch_page
from app.scrapers.parsers import (
    parse_all_locations_page,
    parse_area_page,
    parse_route_page,
    parse_rss_feed,
)

logger = logging.getLogger(__name__)


class ScrapeState:
    """Tracks the current state of a scrape operation."""

    def __init__(self):
        self.running = False
        self.areas_scraped = 0
        self.routes_scraped = 0
        self.current_target = ""
        self.errors: list[str] = []
        self._cancel = False

    def cancel(self):
        self._cancel = True

    @property
    def cancelled(self) -> bool:
        return self._cancel


# Global state tracker
scrape_state = ScrapeState()


async def _save_area(session: AsyncSession, data: dict) -> Area | None:
    """Upsert an area from parsed data."""
    if not data.get("mp_id"):
        return None

    area = await session.get(Area, data["mp_id"])
    if area is None:
        area = Area(mp_id=data["mp_id"])
        session.add(area)

    area.name = data["name"]
    area.name_for_match = data["name_for_match"]
    area.is_name_redacted = data["is_name_redacted"]
    area.url = data["url"]
    area.popularity = data["popularity"]
    area.parent_id = data.get("parent_id")
    area.latitude = data.get("latitude")
    area.longitude = data.get("longitude")
    area.boulder_count = data["boulder_count"]
    area.toprope_count = data["toprope_count"]
    area.sport_count = data["sport_count"]
    area.trad_count = data["trad_count"]

    await session.flush()
    return area


async def _save_route(session: AsyncSession, data: dict) -> Route | None:
    """Upsert a route from parsed data."""
    if not data.get("mp_id"):
        return None

    route = await session.get(Route, data["mp_id"])
    if route is None:
        route = Route(mp_id=data["mp_id"])
        session.add(route)

    route.name = data["name"]
    route.name_for_match = data["name_for_match"]
    route.is_name_redacted = data["is_name_redacted"]
    route.url = data["url"]
    route.popularity = data["popularity"]
    route.area_id = data.get("area_id")
    route.rating = data["rating"]
    route.description = data.get("description")
    route.additional_info = data["additional_info"]
    route.height_value = data.get("height_value")
    route.height_unit = data.get("height_unit")
    route.latitude = data.get("latitude")
    route.longitude = data.get("longitude")

    await session.flush()

    # Clear and re-add grades
    existing_grades = await session.execute(
        select(Grade).where(Grade.route_id == route.mp_id)
    )
    for g in existing_grades.scalars():
        await session.delete(g)
    await session.flush()

    for system, value in data.get("grades", []):
        grade = Grade(route_id=route.mp_id, system=system, value=value)
        session.add(grade)

    # Route types are stored via the association table
    await session.execute(
        route_types.delete().where(route_types.c.route_id == route.mp_id)
    )
    for rt in data.get("types", []):
        await session.execute(
            route_types.insert().values(route_id=route.mp_id, route_type=rt)
        )

    await session.flush()
    return route


async def scrape_route(url: str, session: AsyncSession) -> Route | None:
    """Scrape a single route page and save to DB."""
    html = await fetch_page(url)
    if not html:
        scrape_state.errors.append(f"Failed to fetch route: {url}")
        return None

    data = parse_route_page(html, url)
    route = await _save_route(session, data)
    if route:
        scrape_state.routes_scraped += 1
    return route


async def scrape_area(
    url: str,
    session: AsyncSession,
    depth: int = 0,
    max_depth: int | None = None,
) -> Area | None:
    """Recursively scrape an area and all its children."""
    if scrape_state.cancelled:
        return None

    if max_depth is not None and depth > max_depth:
        return None

    html = await fetch_page(url)
    if not html:
        scrape_state.errors.append(f"Failed to fetch area: {url}")
        return None

    data = parse_area_page(html, url)
    scrape_state.current_target = data.get("name", url)

    area = await _save_area(session, data)
    if not area:
        return None

    scrape_state.areas_scraped += 1

    # Scrape child routes concurrently (batched)
    route_urls = data.get("route_urls", [])
    for batch_start in range(0, len(route_urls), 10):
        if scrape_state.cancelled:
            break
        batch = route_urls[batch_start : batch_start + 10]
        tasks = [scrape_route(u, session) for u in batch]
        await asyncio.gather(*tasks, return_exceptions=True)
        await session.commit()

    # Link popular routes
    for rid in data.get("popular_route_ids", []):
        existing = await session.get(Route, rid)
        if existing:
            await session.execute(
                area_popular_routes.insert()
                .prefix_with("OR IGNORE")
                .values(area_id=area.mp_id, route_id=rid)
            )

    await session.commit()

    # Recurse into sub-areas
    for sub_url in data.get("sub_area_urls", []):
        if scrape_state.cancelled:
            break
        await scrape_area(sub_url, session, depth + 1, max_depth)

    return area


async def build_full_db(max_depth: int | None = None):
    """Build the full database starting from 'All Locations'."""
    scrape_state.__init__()
    scrape_state.running = True

    try:
        all_locations_url = f"{settings.mp_base_url}/route-guide"
        html = await fetch_page(all_locations_url)
        if not html:
            scrape_state.errors.append("Failed to fetch All Locations page")
            return

        top_level_urls = parse_all_locations_page(html)
        logger.info(f"Found {len(top_level_urls)} top-level areas")
        scrape_state.current_target = f"Found {len(top_level_urls)} top-level areas"

        async with async_session() as session:
            for url in top_level_urls:
                if scrape_state.cancelled:
                    break
                await scrape_area(url, session, depth=0, max_depth=max_depth)
                await session.commit()
    except Exception as e:
        logger.exception("Error during full DB build")
        scrape_state.errors.append(str(e))
    finally:
        scrape_state.running = False


async def build_single_area(area_url: str, max_depth: int | None = None):
    """Build DB for a single area and its children."""
    scrape_state.__init__()
    scrape_state.running = True

    try:
        async with async_session() as session:
            await scrape_area(area_url, session, depth=0, max_depth=max_depth)
            await session.commit()
    except Exception as e:
        logger.exception(f"Error scraping area {area_url}")
        scrape_state.errors.append(str(e))
    finally:
        scrape_state.running = False


async def build_incremental(area_id: str):
    """Incremental build using RSS feed for new items."""
    scrape_state.__init__()
    scrape_state.running = True

    try:
        rss_url = (
            f"{settings.mp_base_url}/rss/new"
            f"?selectedIds={area_id}&routes=on&areas=on"
        )
        xml_text = await fetch_page(rss_url)
        if not xml_text:
            scrape_state.errors.append("Failed to fetch RSS feed")
            return

        items = parse_rss_feed(xml_text)
        logger.info(f"Found {len(items)} new items from RSS")

        async with async_session() as session:
            for item in items:
                if scrape_state.cancelled:
                    break
                url = item["url"]
                if "/route/" in url:
                    await scrape_route(url, session)
                elif "/area/" in url:
                    await scrape_area(url, session, max_depth=0)
                await session.commit()
    except Exception as e:
        logger.exception("Error during incremental build")
        scrape_state.errors.append(str(e))
    finally:
        scrape_state.running = False

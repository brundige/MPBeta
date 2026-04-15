"""Tests for route description scraping and storage."""

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.database import Base, Route
from app.scrapers.builder import _save_route
from app.scrapers.parsers import parse_route_page


# ---------------------------------------------------------------------------
# Parser tests
# ---------------------------------------------------------------------------

ROUTE_HTML_WITH_DESCRIPTION = """
<html><body>
  <h1>The Nose</h1>
  <h2 class="inline-block mr-2">
    <span class="rateYDS">5.9 <a><span class="small">YDS</span></a></span>
  </h2>
  <span id="starsWithAvgText-105748391">Avg: 4.3 from 1200 votes</span>
  <div class="mb-half small text-warm">
    <a href="/area/105907743/yosemite">Yosemite</a>
  </div>
  <table class="description-details"><tr><td>GPS:</td><td>37.7325, -119.6275</td></tr></table>
  <table><tr>
    <td>Type:</td>
    <td>Trad, 2900 ft</td>
  </tr></table>
  <div class="fr-view">
    <p>One of the world's most famous big wall routes on El Capitan.</p>
    <p>First climbed in 1958 by Warren Harding.</p>
  </div>
</body></html>
"""

ROUTE_HTML_NO_DESCRIPTION = """
<html><body>
  <h1>Simple Route</h1>
  <h2 class="inline-block mr-2">
    <span class="rateYDS">5.7 <a><span class="small">YDS</span></a></span>
  </h2>
  <div class="mb-half small text-warm">
    <a href="/area/105907743/some-area">Some Area</a>
  </div>
</body></html>
"""

ROUTE_HTML_EMPTY_DESCRIPTION = """
<html><body>
  <h1>Empty Description Route</h1>
  <div class="fr-view">
  </div>
</body></html>
"""


def test_parse_route_page_extracts_description():
    url = "https://www.mountainproject.com/route/105748391/the-nose"
    result = parse_route_page(ROUTE_HTML_WITH_DESCRIPTION, url)

    assert result["description"] is not None
    assert "El Capitan" in result["description"]
    assert "Warren Harding" in result["description"]


def test_parse_route_page_description_is_plain_text():
    """Description should have HTML tags stripped."""
    url = "https://www.mountainproject.com/route/105748391/the-nose"
    result = parse_route_page(ROUTE_HTML_WITH_DESCRIPTION, url)

    assert "<p>" not in result["description"]
    assert "</p>" not in result["description"]


def test_parse_route_page_no_description_is_none():
    url = "https://www.mountainproject.com/route/999999/simple-route"
    result = parse_route_page(ROUTE_HTML_NO_DESCRIPTION, url)

    assert result["description"] is None


def test_parse_route_page_empty_fr_view_is_none():
    """A fr-view div that has only whitespace should not set description."""
    url = "https://www.mountainproject.com/route/111111/empty-desc"
    result = parse_route_page(ROUTE_HTML_EMPTY_DESCRIPTION, url)

    assert result["description"] is None


def test_parse_route_page_description_key_always_present():
    """The description key must always be present in the result dict."""
    url = "https://www.mountainproject.com/route/999999/any-route"
    result = parse_route_page(ROUTE_HTML_NO_DESCRIPTION, url)

    assert "description" in result


# ---------------------------------------------------------------------------
# Builder / DB persistence tests
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def db_session():
    """In-memory SQLite session with the full schema created."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as session:
        yield session

    await engine.dispose()


@pytest.mark.asyncio
async def test_save_route_persists_description(db_session: AsyncSession):
    data = {
        "mp_id": "105748391",
        "name": "The Nose",
        "name_for_match": "the nose",
        "is_name_redacted": False,
        "url": "https://www.mountainproject.com/route/105748391/the-nose",
        "popularity": 50000,
        "area_id": None,
        "rating": 4.3,
        "description": "One of the world's most famous big wall routes on El Capitan.",
        "additional_info": "2900 ft",
        "height_value": 2900.0,
        "height_unit": "ft",
        "latitude": 37.7325,
        "longitude": -119.6275,
        "grades": [],
        "types": [],
    }

    route = await _save_route(db_session, data)
    await db_session.commit()

    fetched = await db_session.get(Route, "105748391")
    assert fetched is not None
    assert fetched.description == "One of the world's most famous big wall routes on El Capitan."


@pytest.mark.asyncio
async def test_save_route_null_description_is_allowed(db_session: AsyncSession):
    data = {
        "mp_id": "999000001",
        "name": "No Desc Route",
        "name_for_match": "no desc route",
        "is_name_redacted": False,
        "url": "https://www.mountainproject.com/route/999000001/no-desc",
        "popularity": 0,
        "area_id": None,
        "rating": 0.0,
        "description": None,
        "additional_info": "",
        "height_value": None,
        "height_unit": None,
        "latitude": None,
        "longitude": None,
        "grades": [],
        "types": [],
    }

    route = await _save_route(db_session, data)
    await db_session.commit()

    fetched = await db_session.get(Route, "999000001")
    assert fetched is not None
    assert fetched.description is None


@pytest.mark.asyncio
async def test_save_route_updates_description_on_rescrape(db_session: AsyncSession):
    """Re-scraping a route should overwrite an existing description."""
    base_data = {
        "mp_id": "105748391",
        "name": "The Nose",
        "name_for_match": "the nose",
        "is_name_redacted": False,
        "url": "https://www.mountainproject.com/route/105748391/the-nose",
        "popularity": 100,
        "area_id": None,
        "rating": 4.0,
        "description": "Old description.",
        "additional_info": "",
        "height_value": None,
        "height_unit": None,
        "latitude": None,
        "longitude": None,
        "grades": [],
        "types": [],
    }
    await _save_route(db_session, base_data)
    await db_session.commit()

    updated_data = {**base_data, "description": "Updated description with more detail."}
    await _save_route(db_session, updated_data)
    await db_session.commit()

    fetched = await db_session.get(Route, "105748391")
    assert fetched.description == "Updated description with more detail."


@pytest.mark.asyncio
async def test_parse_and_save_round_trip(db_session: AsyncSession):
    """Full round-trip: parse HTML, then save to DB and verify description."""
    url = "https://www.mountainproject.com/route/105748391/the-nose"
    data = parse_route_page(ROUTE_HTML_WITH_DESCRIPTION, url)

    route = await _save_route(db_session, data)
    await db_session.commit()

    fetched = await db_session.get(Route, data["mp_id"])
    assert fetched is not None
    assert fetched.description is not None
    assert "El Capitan" in fetched.description

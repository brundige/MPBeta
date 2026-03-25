"""Pydantic schemas for API request/response models."""

from __future__ import annotations

from pydantic import BaseModel


# --- Grade ---

class GradeSchema(BaseModel):
    system: str
    value: str

    model_config = {"from_attributes": True}


# --- Route ---

class RouteBase(BaseModel):
    mp_id: str
    name: str
    url: str | None = None
    popularity: int = 0
    rating: float = 0.0
    additional_info: str = ""
    height_value: float | None = None
    height_unit: str | None = None
    latitude: float | None = None
    longitude: float | None = None

    model_config = {"from_attributes": True}


class RouteListItem(RouteBase):
    grades: list[GradeSchema] = []
    types: list[str] = []


class RouteDetail(RouteBase):
    grades: list[GradeSchema] = []
    types: list[str] = []
    area_id: str | None = None
    breadcrumb: list[AreaSummary] = []


# --- Area ---

class AreaSummary(BaseModel):
    mp_id: str
    name: str
    url: str | None = None

    model_config = {"from_attributes": True}


class AreaBase(BaseModel):
    mp_id: str
    name: str
    url: str | None = None
    popularity: int = 0
    latitude: float | None = None
    longitude: float | None = None
    boulder_count: int = 0
    toprope_count: int = 0
    sport_count: int = 0
    trad_count: int = 0

    model_config = {"from_attributes": True}


class AreaListItem(AreaBase):
    pass


class AreaDetail(AreaBase):
    parent_id: str | None = None
    sub_areas: list[AreaSummary] = []
    routes: list[RouteListItem] = []
    popular_routes: list[RouteListItem] = []
    breadcrumb: list[AreaSummary] = []


# --- Search ---

class SearchResult(BaseModel):
    areas: list[AreaListItem] = []
    routes: list[RouteListItem] = []
    total: int = 0


# --- Scraper Status ---

class ScrapeStatus(BaseModel):
    running: bool
    areas_scraped: int = 0
    routes_scraped: int = 0
    current_target: str = ""
    errors: list[str] = []


# Fix forward references
RouteDetail.model_rebuild()
AreaDetail.model_rebuild()

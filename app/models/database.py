"""SQLAlchemy ORM models mirroring the MountainProject C# entities."""

from __future__ import annotations

import enum

from sqlalchemy import (
    Boolean,
    Column,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


# --- Enums ---


class RouteType(str, enum.Enum):
    boulder = "Boulder"
    toprope = "TopRope"
    sport = "Sport"
    trad = "Trad"
    aid = "Aid"
    ice = "Ice"
    mixed = "Mixed"
    alpine = "Alpine"
    snow = "Snow"


class GradeSystem(str, enum.Enum):
    yds = "YDS"
    french = "French"
    ewbanks = "Ewbanks"
    uiaa = "UIAA"
    south_africa = "SouthAfrica"
    british = "British"
    hueco = "Hueco"
    fontainebleau = "Fontainebleau"
    ice = "Ice"
    aid = "Aid"
    mixed = "Mixed"
    snow = "Snow"
    unlabeled = "Unlabeled"


# Many-to-many: routes <-> route types
route_types = Table(
    "route_types",
    Base.metadata,
    Column("route_id", String, ForeignKey("routes.mp_id"), primary_key=True),
    Column("route_type", Enum(RouteType), primary_key=True),
)

# Many-to-many: areas <-> popular route IDs
area_popular_routes = Table(
    "area_popular_routes",
    Base.metadata,
    Column("area_id", String, ForeignKey("areas.mp_id"), primary_key=True),
    Column("route_id", String, ForeignKey("routes.mp_id"), primary_key=True),
)


class Area(Base):
    __tablename__ = "areas"

    mp_id = Column(String, primary_key=True)
    name = Column(String, nullable=False, index=True)
    name_for_match = Column(String, index=True)
    is_name_redacted = Column(Boolean, default=False)
    url = Column(String)
    popularity = Column(Integer, default=0)
    parent_id = Column(String, ForeignKey("areas.mp_id"), nullable=True, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    # Statistics
    boulder_count = Column(Integer, default=0)
    toprope_count = Column(Integer, default=0)
    sport_count = Column(Integer, default=0)
    trad_count = Column(Integer, default=0)

    # Relationships
    parent = relationship("Area", remote_side=[mp_id], back_populates="sub_areas")
    sub_areas = relationship("Area", back_populates="parent", cascade="all, delete-orphan")
    routes = relationship("Route", back_populates="area", cascade="all, delete-orphan")
    popular_routes = relationship("Route", secondary=area_popular_routes)

    def __repr__(self) -> str:
        return f"<Area {self.name} ({self.mp_id})>"


class Route(Base):
    __tablename__ = "routes"

    mp_id = Column(String, primary_key=True)
    name = Column(String, nullable=False, index=True)
    name_for_match = Column(String, index=True)
    is_name_redacted = Column(Boolean, default=False)
    url = Column(String)
    popularity = Column(Integer, default=0)
    area_id = Column(String, ForeignKey("areas.mp_id"), nullable=True, index=True)
    rating = Column(Float, default=0.0)
    description = Column(Text, nullable=True)
    additional_info = Column(Text, default="")
    height_value = Column(Float, nullable=True)
    height_unit = Column(String, nullable=True)  # "ft" or "m"
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    # Relationships
    area = relationship("Area", back_populates="routes")
    grades = relationship("Grade", back_populates="route", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Route {self.name} ({self.mp_id})>"


class Grade(Base):
    __tablename__ = "grades"

    id = Column(Integer, primary_key=True, autoincrement=True)
    route_id = Column(String, ForeignKey("routes.mp_id"), nullable=False, index=True)
    system = Column(Enum(GradeSystem), nullable=False)
    value = Column(String, nullable=False)

    route = relationship("Route", back_populates="grades")

    def __repr__(self) -> str:
        return f"<Grade {self.system.value}: {self.value}>"

"""initial_schema

Revision ID: cad359089722
Revises: 
Create Date: 2026-04-10 15:01:35.974669

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'cad359089722'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "areas",
        sa.Column("mp_id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("name_for_match", sa.String(), nullable=True),
        sa.Column("is_name_redacted", sa.Boolean(), nullable=True),
        sa.Column("url", sa.String(), nullable=True),
        sa.Column("popularity", sa.Integer(), nullable=True),
        sa.Column("parent_id", sa.String(), sa.ForeignKey("areas.mp_id"), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("boulder_count", sa.Integer(), nullable=True),
        sa.Column("toprope_count", sa.Integer(), nullable=True),
        sa.Column("sport_count", sa.Integer(), nullable=True),
        sa.Column("trad_count", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("mp_id"),
    )
    op.create_index("ix_areas_name", "areas", ["name"])
    op.create_index("ix_areas_name_for_match", "areas", ["name_for_match"])
    op.create_index("ix_areas_parent_id", "areas", ["parent_id"])

    op.create_table(
        "routes",
        sa.Column("mp_id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("name_for_match", sa.String(), nullable=True),
        sa.Column("is_name_redacted", sa.Boolean(), nullable=True),
        sa.Column("url", sa.String(), nullable=True),
        sa.Column("popularity", sa.Integer(), nullable=True),
        sa.Column("area_id", sa.String(), sa.ForeignKey("areas.mp_id"), nullable=True),
        sa.Column("rating", sa.Float(), nullable=True),
        sa.Column("additional_info", sa.Text(), nullable=True),
        sa.Column("height_value", sa.Float(), nullable=True),
        sa.Column("height_unit", sa.String(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("mp_id"),
    )
    op.create_index("ix_routes_name", "routes", ["name"])
    op.create_index("ix_routes_name_for_match", "routes", ["name_for_match"])
    op.create_index("ix_routes_area_id", "routes", ["area_id"])

    op.create_table(
        "grades",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("route_id", sa.String(), sa.ForeignKey("routes.mp_id"), nullable=False),
        sa.Column("system", sa.String(), nullable=False),
        sa.Column("value", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_grades_route_id", "grades", ["route_id"])

    op.create_table(
        "route_types",
        sa.Column("route_id", sa.String(), sa.ForeignKey("routes.mp_id"), nullable=False),
        sa.Column("route_type", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("route_id", "route_type"),
    )

    op.create_table(
        "area_popular_routes",
        sa.Column("area_id", sa.String(), sa.ForeignKey("areas.mp_id"), nullable=False),
        sa.Column("route_id", sa.String(), sa.ForeignKey("routes.mp_id"), nullable=False),
        sa.PrimaryKeyConstraint("area_id", "route_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("area_popular_routes")
    op.drop_table("route_types")
    op.drop_index("ix_grades_route_id", table_name="grades")
    op.drop_table("grades")
    op.drop_index("ix_routes_area_id", table_name="routes")
    op.drop_index("ix_routes_name_for_match", table_name="routes")
    op.drop_index("ix_routes_name", table_name="routes")
    op.drop_table("routes")
    op.drop_index("ix_areas_parent_id", table_name="areas")
    op.drop_index("ix_areas_name_for_match", table_name="areas")
    op.drop_index("ix_areas_name", table_name="areas")
    op.drop_table("areas")

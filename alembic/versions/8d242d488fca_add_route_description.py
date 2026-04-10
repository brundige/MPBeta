"""add_route_description

Revision ID: 8d242d488fca
Revises: cad359089722
Create Date: 2026-04-10 15:02:42.960104

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8d242d488fca'
down_revision: Union[str, Sequence[str], None] = 'cad359089722'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("routes", sa.Column("description", sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("routes", "description")

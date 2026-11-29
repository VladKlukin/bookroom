"""Prevent overlapping bookings

Revision ID: 02ab5a201a2e
Revises: bb0e378c3002
Create Date: 2026-11-29 20:01:07.808036

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '02ab5a201a2e'
down_revision: Union[str, Sequence[str], None] = 'bb0e378c3002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("create extension if not exists btree_gist")
    op.execute("""
        alter table bookings
        add constraint booking_no_overlap
        exclude using gist (
            room_id with =,
            (tstzrange(starts_at, ends_at, '[)')) with &&
        )
    """)


def downgrade() -> None:
    op.drop_constraint("booking_no_overlap", "bookings")
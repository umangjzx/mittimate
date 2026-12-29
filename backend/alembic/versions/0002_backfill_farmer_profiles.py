"""Create farmer profiles for FARMER users who signed up without one

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-29 00:00:00.000000
"""
from __future__ import annotations

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO farmers (id, user_id)
        SELECT gen_random_uuid(), u.id
        FROM users u
        LEFT JOIN farmers f ON f.user_id = u.id
        WHERE u.role = 'FARMER' AND f.id IS NULL
        """
    )


def downgrade() -> None:
    # Backfilled profiles may own fields by now, and deleting them would
    # cascade to those fields, so they are kept.
    pass

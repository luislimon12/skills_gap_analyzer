"""How far back the previous scan reached, so capped scans can mark jobs stale too.

Existing rows get NULL ("covered the whole slice"), which is correct: until now
previous_scan_started_at was only recorded for scans that reached the end.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-27
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("backfill_tasks") as batch:
        batch.add_column(sa.Column("previous_scan_horizon", sa.Date))


def downgrade() -> None:
    with op.batch_alter_table("backfill_tasks") as batch:
        batch.drop_column("previous_scan_horizon")

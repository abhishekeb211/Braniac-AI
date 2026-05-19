"""Add instrument master fields to assets.

Revision ID: 013
Revises: 012
Create Date: 2026-05-17
"""

from alembic import op


revision = "013"
down_revision = "012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE assets ADD COLUMN IF NOT EXISTS lot_size INTEGER")
    op.execute("ALTER TABLE assets ADD COLUMN IF NOT EXISTS tick_size NUMERIC(12, 6)")
    op.execute("ALTER TABLE assets ADD COLUMN IF NOT EXISTS expiry DATE")
    op.execute("ALTER TABLE assets ADD COLUMN IF NOT EXISTS strike_price NUMERIC(18, 6)")
    op.execute("ALTER TABLE assets ADD COLUMN IF NOT EXISTS option_type VARCHAR(8)")
    op.execute("ALTER TABLE assets ADD COLUMN IF NOT EXISTS sector VARCHAR(64)")
    op.execute("ALTER TABLE assets ADD COLUMN IF NOT EXISTS index_membership VARCHAR(128)")
    op.execute("ALTER TABLE assets ADD COLUMN IF NOT EXISTS trading_status VARCHAR(16) DEFAULT 'active' NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS trading_status")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS index_membership")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS sector")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS option_type")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS strike_price")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS expiry")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS tick_size")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS lot_size")

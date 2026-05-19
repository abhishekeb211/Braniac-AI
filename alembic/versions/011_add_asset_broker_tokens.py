"""Add broker token columns to assets.

Revision ID: 011
Revises: 010
Create Date: 2026-05-17
"""

from alembic import op


revision = "011"
down_revision = "010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE assets ADD COLUMN IF NOT EXISTS zerodha_token BIGINT")
    op.execute("ALTER TABLE assets ADD COLUMN IF NOT EXISTS angel_token VARCHAR(32)")
    op.execute("ALTER TABLE trading_setups ADD COLUMN IF NOT EXISTS position_size NUMERIC(18, 6)")
    op.execute(
        "ALTER TABLE trading_setups ADD COLUMN IF NOT EXISTS event_risk_flag BOOLEAN DEFAULT FALSE NOT NULL"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE trading_setups DROP COLUMN IF EXISTS event_risk_flag")
    op.execute("ALTER TABLE trading_setups DROP COLUMN IF EXISTS position_size")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS angel_token")
    op.execute("ALTER TABLE assets DROP COLUMN IF EXISTS zerodha_token")

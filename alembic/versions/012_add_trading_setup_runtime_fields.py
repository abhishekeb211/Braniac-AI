"""Add runtime fields to trading_setups.

Revision ID: 012
Revises: 011
Create Date: 2026-05-17
"""

from alembic import op


revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE trading_setups ADD COLUMN IF NOT EXISTS position_size NUMERIC(18, 6)")
    op.execute(
        "ALTER TABLE trading_setups ADD COLUMN IF NOT EXISTS event_risk_flag BOOLEAN DEFAULT FALSE NOT NULL"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE trading_setups DROP COLUMN IF EXISTS event_risk_flag")
    op.execute("ALTER TABLE trading_setups DROP COLUMN IF EXISTS position_size")

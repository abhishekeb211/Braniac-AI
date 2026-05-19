"""Normalize signal contract values.

Revision ID: 007
Revises: 006
Create Date: 2026-05-11
"""

from alembic import op


revision = "007"
down_revision = "006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE signals
        SET signal = CASE UPPER(signal)
            WHEN 'BULLISH' THEN 'BUY'
            WHEN 'BEARISH' THEN 'SELL'
            WHEN 'NEUTRAL' THEN 'HOLD'
            WHEN 'AVOID' THEN 'AVOID'
            WHEN 'BUY' THEN 'BUY'
            WHEN 'SELL' THEN 'SELL'
            WHEN 'HOLD' THEN 'HOLD'
            ELSE 'HOLD'
        END
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE signals
        SET signal = CASE UPPER(signal)
            WHEN 'BUY' THEN 'bullish'
            WHEN 'SELL' THEN 'bearish'
            WHEN 'HOLD' THEN 'neutral'
            WHEN 'AVOID' THEN 'avoid'
            ELSE LOWER(signal)
        END
        """
    )


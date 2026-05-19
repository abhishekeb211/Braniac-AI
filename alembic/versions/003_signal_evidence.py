"""Signal evidence trail — Phase 8 column additions to signals table.

Adds to signals:
  - timeframe           VARCHAR(8)   NOT NULL DEFAULT '1d'
  - direction           VARCHAR(8)   NULL
  - entry_price         NUMERIC(18,6) NULL
  - stop_loss           NUMERIC(18,6) NULL
  - target_1            NUMERIC(18,6) NULL
  - target_2            NUMERIC(18,6) NULL
  - target_3            NUMERIC(18,6) NULL
  - rrr                 FLOAT        NULL
  - invalidation_text   TEXT         NULL
  - trigger_reason      TEXT         NULL
  - evidence            JSONB        NULL
  - score_components    JSONB        NULL
  - rejection_reason    TEXT         NULL
  - data_quality_state  VARCHAR(32)  NULL
  - event_risk_flag     BOOLEAN      NOT NULL DEFAULT false
  - pattern_event_id    BIGINT       NULL → FK pattern_events(id)
  - setup_id            BIGINT       NULL → FK trading_setups(id)

Revision ID: 003
Revises: 002
Create Date: 2026-05-06
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("signals", sa.Column("timeframe", sa.String(8), server_default="1d", nullable=False))
    op.add_column("signals", sa.Column("direction", sa.String(8), nullable=True))
    op.add_column("signals", sa.Column("entry_price", sa.Numeric(18, 6), nullable=True))
    op.add_column("signals", sa.Column("stop_loss", sa.Numeric(18, 6), nullable=True))
    op.add_column("signals", sa.Column("target_1", sa.Numeric(18, 6), nullable=True))
    op.add_column("signals", sa.Column("target_2", sa.Numeric(18, 6), nullable=True))
    op.add_column("signals", sa.Column("target_3", sa.Numeric(18, 6), nullable=True))
    op.add_column("signals", sa.Column("rrr", sa.Float(), nullable=True))
    op.add_column("signals", sa.Column("invalidation_text", sa.Text(), nullable=True))
    op.add_column("signals", sa.Column("trigger_reason", sa.Text(), nullable=True))
    op.add_column(
        "signals",
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "signals",
        sa.Column("score_components", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("signals", sa.Column("rejection_reason", sa.Text(), nullable=True))
    op.add_column("signals", sa.Column("data_quality_state", sa.String(32), nullable=True))
    op.add_column(
        "signals",
        sa.Column("event_risk_flag", sa.Boolean(), server_default="false", nullable=False),
    )
    op.add_column(
        "signals",
        sa.Column(
            "pattern_event_id",
            sa.BigInteger(),
            sa.ForeignKey("pattern_events.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "signals",
        sa.Column(
            "setup_id",
            sa.BigInteger(),
            sa.ForeignKey("trading_setups.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    # Index new FK columns + direction for fast signal queries
    op.create_index("ix_signals_direction", "signals", ["direction"])
    op.create_index("ix_signals_pattern_event_id", "signals", ["pattern_event_id"])
    op.create_index("ix_signals_setup_id", "signals", ["setup_id"])


def downgrade() -> None:
    op.drop_index("ix_signals_setup_id", table_name="signals")
    op.drop_index("ix_signals_pattern_event_id", table_name="signals")
    op.drop_index("ix_signals_direction", table_name="signals")

    for col in (
        "setup_id",
        "pattern_event_id",
        "event_risk_flag",
        "data_quality_state",
        "rejection_reason",
        "score_components",
        "evidence",
        "trigger_reason",
        "invalidation_text",
        "rrr",
        "target_3",
        "target_2",
        "target_1",
        "stop_loss",
        "entry_price",
        "direction",
        "timeframe",
    ):
        op.drop_column("signals", col)

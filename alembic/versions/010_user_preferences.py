"""Add user preferences table for profile personalization.

Revision ID: 010
Revises: 009
Create Date: 2026-05-17
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_preferences",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("display_name", sa.String(length=128), nullable=True),
        sa.Column("default_market", sa.String(length=32), nullable=True),
        sa.Column("default_instrument_type", sa.String(length=32), nullable=True),
        sa.Column("theme", sa.String(length=16), server_default="light", nullable=False),
        sa.Column("default_chart_timeframe", sa.String(length=8), server_default="1d", nullable=False),
        sa.Column("default_order_quantity", sa.Integer(), server_default="1", nullable=False),
        sa.Column("default_order_type", sa.String(length=32), server_default="limit", nullable=False),
        sa.Column("notification_preferences", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("saved_layout", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("watchlist_sync_enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_user_preferences_user_id"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_user_preferences_user_id"),
    )
    op.create_index(op.f("ix_user_preferences_user_id"), "user_preferences", ["user_id"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_user_preferences_user_id"), table_name="user_preferences")
    op.drop_table("user_preferences")

"""Add option strategy builder tables.

Revision ID: 018
Revises: 017
Create Date: 2026-05-17
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "018"
down_revision = "017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "option_strategies",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("underlying_symbol", sa.String(length=64), nullable=False),
        sa.Column("template_name", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="saved"),
        sa.Column("scenario", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_option_strategies_user_id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_option_strategies_user_id", "option_strategies", ["user_id"])
    op.create_index("ix_option_strategies_underlying_symbol", "option_strategies", ["underlying_symbol"])
    op.create_index("ix_option_strategies_template_name", "option_strategies", ["template_name"])
    op.create_index("ix_option_strategies_status", "option_strategies", ["status"])
    op.create_index("ix_option_strategies_created_at", "option_strategies", ["created_at"])

    op.create_table(
        "option_strategy_legs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("strategy_id", sa.BigInteger(), nullable=False),
        sa.Column("option_type", sa.String(length=4), nullable=False),
        sa.Column("side", sa.String(length=4), nullable=False),
        sa.Column("strike_price", sa.Numeric(18, 6), nullable=False),
        sa.Column("expiry", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("premium", sa.Numeric(18, 6), nullable=False),
        sa.Column("delta", sa.Float(), nullable=True),
        sa.Column("gamma", sa.Float(), nullable=True),
        sa.Column("theta", sa.Float(), nullable=True),
        sa.Column("vega", sa.Float(), nullable=True),
        sa.Column("rho", sa.Float(), nullable=True),
        sa.Column("leg_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["strategy_id"], ["option_strategies.id"], name="fk_option_strategy_legs_strategy_id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_option_strategy_legs_strategy_id", "option_strategy_legs", ["strategy_id"])
    op.create_index("ix_option_strategy_legs_expiry", "option_strategy_legs", ["expiry"])


def downgrade() -> None:
    op.drop_index("ix_option_strategy_legs_expiry", table_name="option_strategy_legs")
    op.drop_index("ix_option_strategy_legs_strategy_id", table_name="option_strategy_legs")
    op.drop_table("option_strategy_legs")
    op.drop_index("ix_option_strategies_created_at", table_name="option_strategies")
    op.drop_index("ix_option_strategies_status", table_name="option_strategies")
    op.drop_index("ix_option_strategies_template_name", table_name="option_strategies")
    op.drop_index("ix_option_strategies_underlying_symbol", table_name="option_strategies")
    op.drop_index("ix_option_strategies_user_id", table_name="option_strategies")
    op.drop_table("option_strategies")


"""Add option chain snapshots.

Revision ID: 017
Revises: 016
Create Date: 2026-05-17
"""

from alembic import op
import sqlalchemy as sa


revision = "017"
down_revision = "016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "option_chain_snapshots",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("underlying_asset_id", sa.Integer(), nullable=False),
        sa.Column("option_asset_id", sa.Integer(), nullable=True),
        sa.Column("underlying_symbol", sa.String(length=64), nullable=False),
        sa.Column("expiry", sa.Date(), nullable=False),
        sa.Column("strike_price", sa.Numeric(18, 6), nullable=False),
        sa.Column("option_type", sa.String(length=4), nullable=False),
        sa.Column("last_price", sa.Numeric(18, 6), nullable=True),
        sa.Column("bid", sa.Numeric(18, 6), nullable=True),
        sa.Column("ask", sa.Numeric(18, 6), nullable=True),
        sa.Column("volume", sa.Numeric(24, 2), nullable=True),
        sa.Column("open_interest", sa.Numeric(24, 2), nullable=True),
        sa.Column("change_in_oi", sa.Numeric(24, 2), nullable=True),
        sa.Column("implied_volatility", sa.Float(), nullable=True),
        sa.Column("delta", sa.Float(), nullable=True),
        sa.Column("gamma", sa.Float(), nullable=True),
        sa.Column("theta", sa.Float(), nullable=True),
        sa.Column("vega", sa.Float(), nullable=True),
        sa.Column("rho", sa.Float(), nullable=True),
        sa.Column("underlying_price", sa.Numeric(18, 6), nullable=True),
        sa.Column("data_source", sa.String(length=32), nullable=False, server_default="internal"),
        sa.Column("snapshot_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["underlying_asset_id"], ["assets.id"], name="fk_option_chain_underlying_asset_id"),
        sa.ForeignKeyConstraint(["option_asset_id"], ["assets.id"], name="fk_option_chain_option_asset_id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_option_chain_underlying_asset_id", "option_chain_snapshots", ["underlying_asset_id"])
    op.create_index("ix_option_chain_option_asset_id", "option_chain_snapshots", ["option_asset_id"])
    op.create_index("ix_option_chain_underlying_symbol", "option_chain_snapshots", ["underlying_symbol"])
    op.create_index("ix_option_chain_expiry", "option_chain_snapshots", ["expiry"])
    op.create_index("ix_option_chain_strike_price", "option_chain_snapshots", ["strike_price"])
    op.create_index("ix_option_chain_option_type", "option_chain_snapshots", ["option_type"])
    op.create_index("ix_option_chain_snapshot_at", "option_chain_snapshots", ["snapshot_at"])


def downgrade() -> None:
    op.drop_index("ix_option_chain_snapshot_at", table_name="option_chain_snapshots")
    op.drop_index("ix_option_chain_option_type", table_name="option_chain_snapshots")
    op.drop_index("ix_option_chain_strike_price", table_name="option_chain_snapshots")
    op.drop_index("ix_option_chain_expiry", table_name="option_chain_snapshots")
    op.drop_index("ix_option_chain_underlying_symbol", table_name="option_chain_snapshots")
    op.drop_index("ix_option_chain_option_asset_id", table_name="option_chain_snapshots")
    op.drop_index("ix_option_chain_underlying_asset_id", table_name="option_chain_snapshots")
    op.drop_table("option_chain_snapshots")


"""Add orders and order executions tables.

Revision ID: 015
Revises: 014
Create Date: 2026-05-17
"""

from alembic import op
import sqlalchemy as sa


revision = "015"
down_revision = "014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "orders",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("side", sa.String(length=4), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("order_type", sa.String(length=32), nullable=False),
        sa.Column("product_type", sa.String(length=16), nullable=False, server_default="delivery"),
        sa.Column("validity", sa.String(length=16), nullable=False, server_default="DAY"),
        sa.Column("disclosed_quantity", sa.Integer(), nullable=True),
        sa.Column("price", sa.Numeric(18, 6), nullable=True),
        sa.Column("trigger_price", sa.Numeric(18, 6), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="PENDING"),
        sa.Column("average_price", sa.Numeric(18, 6), nullable=True),
        sa.Column("filled_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("remaining_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_orders_user_id"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], name="fk_orders_asset_id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_orders_user_id", "orders", ["user_id"])
    op.create_index("ix_orders_asset_id", "orders", ["asset_id"])
    op.create_index("ix_orders_created_at", "orders", ["created_at"])

    op.create_table(
        "order_trades",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("order_id", sa.BigInteger(), nullable=False),
        sa.Column("trade_price", sa.Numeric(18, 6), nullable=False),
        sa.Column("trade_quantity", sa.Integer(), nullable=False),
        sa.Column("trade_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("side", sa.String(length=4), nullable=False),
        sa.Column("symbol_snapshot", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], name="fk_order_trades_order_id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_order_trades_order_id", "order_trades", ["order_id"])
    op.create_index("ix_order_trades_trade_time", "order_trades", ["trade_time"])


def downgrade() -> None:
    op.drop_index("ix_order_trades_trade_time", table_name="order_trades")
    op.drop_index("ix_order_trades_order_id", table_name="order_trades")
    op.drop_table("order_trades")
    op.drop_index("ix_orders_created_at", table_name="orders")
    op.drop_index("ix_orders_asset_id", table_name="orders")
    op.drop_index("ix_orders_user_id", table_name="orders")
    op.drop_table("orders")

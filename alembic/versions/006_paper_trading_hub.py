"""Add paper trading hub.

Revision ID: 006
Revises: 005
Create Date: 2026-05-09
"""

from alembic import op
import sqlalchemy as sa

revision = "006"
down_revision = "005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create paper_trades table
    op.create_table(
        "paper_trades",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("bot_id", sa.Integer(), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("direction", sa.String(length=8), nullable=False),
        sa.Column("entry_price", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("exit_price", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("points_pnl", sa.Float(), server_default="0.0", nullable=False),
        sa.Column("reasoning", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="OPEN", nullable=False),
        sa.Column("risk_profile", sa.String(length=32), server_default="LOW_RISK", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["bot_id"], ["bots.id"], name="fk_paper_trades_bot_id"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], name="fk_paper_trades_asset_id")
    )
    op.create_index(op.f("ix_paper_trades_bot_id"), "paper_trades", ["bot_id"], unique=False)
    op.create_index(op.f("ix_paper_trades_asset_id"), "paper_trades", ["asset_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_paper_trades_asset_id"), table_name="paper_trades")
    op.drop_index(op.f("ix_paper_trades_bot_id"), table_name="paper_trades")
    op.drop_table("paper_trades")

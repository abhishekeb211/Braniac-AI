"""Add automation and bots tables.

Revision ID: 005
Revises: 004
Create Date: 2026-05-09
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Create automation_rules table
    op.create_table(
        "automation_rules",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("trigger_type", sa.String(length=64), nullable=False),
        sa.Column("trigger_config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("action_config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], name="fk_automation_rules_asset_id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_automation_rules_user_id")
    )
    op.create_index(op.f("ix_automation_rules_asset_id"), "automation_rules", ["asset_id"], unique=False)
    op.create_index(op.f("ix_automation_rules_user_id"), "automation_rules", ["user_id"], unique=False)

    # 2. Create bots table
    op.create_table(
        "bots",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("bot_type", sa.String(length=64), nullable=False),
        sa.Column("asset_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="paused", nullable=False),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("safety_settings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("current_state", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], name="fk_bots_asset_id"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_bots_user_id")
    )
    op.create_index(op.f("ix_bots_asset_id"), "bots", ["asset_id"], unique=False)
    op.create_index(op.f("ix_bots_user_id"), "bots", ["user_id"], unique=False)

    # 3. Create bot_logs table
    op.create_table(
        "bot_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("bot_id", sa.Integer(), nullable=True),
        sa.Column("rule_id", sa.Integer(), nullable=True),
        sa.Column("log_type", sa.String(length=32), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["bot_id"], ["bots.id"], name="fk_bot_logs_bot_id"),
        sa.ForeignKeyConstraint(["rule_id"], ["automation_rules.id"], name="fk_bot_logs_rule_id")
    )
    op.create_index(op.f("ix_bot_logs_bot_id"), "bot_logs", ["bot_id"], unique=False)
    op.create_index(op.f("ix_bot_logs_rule_id"), "bot_logs", ["rule_id"], unique=False)
    op.create_index(op.f("ix_bot_logs_created_at"), "bot_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_bot_logs_created_at"), table_name="bot_logs")
    op.drop_index(op.f("ix_bot_logs_rule_id"), table_name="bot_logs")
    op.drop_index(op.f("ix_bot_logs_bot_id"), table_name="bot_logs")
    op.drop_table("bot_logs")

    op.drop_index(op.f("ix_bots_user_id"), table_name="bots")
    op.drop_index(op.f("ix_bots_asset_id"), table_name="bots")
    op.drop_table("bots")

    op.drop_index(op.f("ix_automation_rules_user_id"), table_name="automation_rules")
    op.drop_index(op.f("ix_automation_rules_asset_id"), table_name="automation_rules")
    op.drop_table("automation_rules")

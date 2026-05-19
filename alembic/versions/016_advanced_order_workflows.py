"""Add advanced order workflows and legs tables.

Revision ID: 016
Revises: 015
Create Date: 2026-05-17
"""

from alembic import op
import sqlalchemy as sa


revision = "016"
down_revision = "015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "advanced_order_workflows",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("workflow_key", sa.String(length=64), nullable=False),
        sa.Column("workflow_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="PENDING"),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_advanced_order_workflows_user_id"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workflow_key", name="uq_advanced_order_workflows_key"),
    )
    op.create_index("ix_advanced_order_workflows_user_id", "advanced_order_workflows", ["user_id"])
    op.create_index("ix_advanced_order_workflows_workflow_type", "advanced_order_workflows", ["workflow_type"])
    op.create_index("ix_advanced_order_workflows_created_at", "advanced_order_workflows", ["created_at"])

    op.create_table(
        "advanced_order_legs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("workflow_id", sa.BigInteger(), nullable=False),
        sa.Column("order_id", sa.BigInteger(), nullable=True),
        sa.Column("leg_label", sa.String(length=32), nullable=False, server_default="LEG"),
        sa.Column("leg_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="PENDING"),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["workflow_id"], ["advanced_order_workflows.id"], name="fk_advanced_order_legs_workflow_id"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], name="fk_advanced_order_legs_order_id"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workflow_id", "leg_index", name="uq_advanced_workflow_leg_index"),
    )
    op.create_index("ix_advanced_order_legs_workflow_id", "advanced_order_legs", ["workflow_id"])
    op.create_index("ix_advanced_order_legs_order_id", "advanced_order_legs", ["order_id"])


def downgrade() -> None:
    op.drop_index("ix_advanced_order_legs_order_id", table_name="advanced_order_legs")
    op.drop_index("ix_advanced_order_legs_workflow_id", table_name="advanced_order_legs")
    op.drop_table("advanced_order_legs")
    op.drop_index("ix_advanced_order_workflows_created_at", table_name="advanced_order_workflows")
    op.drop_index("ix_advanced_order_workflows_workflow_type", table_name="advanced_order_workflows")
    op.drop_index("ix_advanced_order_workflows_user_id", table_name="advanced_order_workflows")
    op.drop_table("advanced_order_workflows")

"""Single-run pipeline and saved prediction metadata.

Revision ID: 008
Revises: 007
Create Date: 2026-05-14
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pipeline_runs",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("trigger", sa.String(32), nullable=False, server_default="api"),
        sa.Column("status", sa.String(16), nullable=False, server_default="queued"),
        sa.Column("requested_symbols", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("requested_stages", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("force_recompute", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("freshness_minutes", sa.Integer(), nullable=False, server_default="1440"),
        sa.Column("include_intraday", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("generate_report", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("total_assets", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("processed_assets", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_inserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_reused", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_skipped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("progress_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("run_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pipeline_runs_status", "pipeline_runs", ["status"])
    op.create_index("ix_pipeline_runs_created_at", "pipeline_runs", ["created_at"])

    op.create_table(
        "pipeline_asset_results",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("pipeline_runs.id"), nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=True),
        sa.Column("symbol", sa.String(64), nullable=True),
        sa.Column("stage", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("input_hash", sa.String(64), nullable=True),
        sa.Column("output_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("rows_inserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_reused", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_skipped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("freshness_state", sa.String(32), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "asset_id", "stage", name="uq_pipeline_asset_stage"),
    )
    op.create_index("ix_pipeline_asset_results_run_id", "pipeline_asset_results", ["run_id"])
    op.create_index("ix_pipeline_asset_results_asset_id", "pipeline_asset_results", ["asset_id"])
    op.create_index("ix_pipeline_asset_results_symbol", "pipeline_asset_results", ["symbol"])
    op.create_index("ix_pipeline_asset_results_stage", "pipeline_asset_results", ["stage"])
    op.create_index("ix_pipeline_asset_results_status", "pipeline_asset_results", ["status"])
    op.create_index("ix_pipeline_asset_results_input_hash", "pipeline_asset_results", ["input_hash"])

    op.add_column("predictions", sa.Column("input_hash", sa.String(64), nullable=True))
    op.add_column("predictions", sa.Column("pipeline_run_id", sa.String(36), nullable=True))
    op.create_foreign_key("fk_predictions_pipeline_run_id", "predictions", "pipeline_runs", ["pipeline_run_id"], ["id"])
    op.create_index("ix_predictions_input_hash", "predictions", ["input_hash"])
    op.create_index("ix_predictions_pipeline_run_id", "predictions", ["pipeline_run_id"])

    op.add_column("signals", sa.Column("input_hash", sa.String(64), nullable=True))
    op.add_column("signals", sa.Column("signal_as_of", sa.DateTime(timezone=True), nullable=True))
    op.add_column("signals", sa.Column("pipeline_run_id", sa.String(36), nullable=True))
    op.create_foreign_key("fk_signals_pipeline_run_id", "signals", "pipeline_runs", ["pipeline_run_id"], ["id"])
    op.create_index("ix_signals_input_hash", "signals", ["input_hash"])
    op.create_index("ix_signals_signal_as_of", "signals", ["signal_as_of"])
    op.create_index("ix_signals_pipeline_run_id", "signals", ["pipeline_run_id"])

    op.execute(
        """
        DELETE FROM features a
        USING features b
        WHERE a.asset_id = b.asset_id
          AND a.feature_date = b.feature_date
          AND a.feature_name = b.feature_name
          AND a.id < b.id
        """
    )
    op.create_unique_constraint(
        "uq_feature_snapshot",
        "features",
        ["asset_id", "feature_date", "feature_name"],
    )
    op.create_unique_constraint(
        "uq_prediction_snapshot",
        "predictions",
        ["asset_id", "model_name", "model_version", "prediction_date", "horizon_days", "input_hash"],
    )
    op.create_unique_constraint(
        "uq_signal_snapshot",
        "signals",
        ["asset_id", "timeframe", "signal_as_of", "input_hash"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_signal_snapshot", "signals", type_="unique")
    op.drop_constraint("uq_prediction_snapshot", "predictions", type_="unique")
    op.drop_constraint("uq_feature_snapshot", "features", type_="unique")

    op.drop_index("ix_signals_pipeline_run_id", table_name="signals")
    op.drop_index("ix_signals_signal_as_of", table_name="signals")
    op.drop_index("ix_signals_input_hash", table_name="signals")
    op.drop_constraint("fk_signals_pipeline_run_id", "signals", type_="foreignkey")
    op.drop_column("signals", "pipeline_run_id")
    op.drop_column("signals", "signal_as_of")
    op.drop_column("signals", "input_hash")

    op.drop_index("ix_predictions_pipeline_run_id", table_name="predictions")
    op.drop_index("ix_predictions_input_hash", table_name="predictions")
    op.drop_constraint("fk_predictions_pipeline_run_id", "predictions", type_="foreignkey")
    op.drop_column("predictions", "pipeline_run_id")
    op.drop_column("predictions", "input_hash")

    op.drop_table("pipeline_asset_results")
    op.drop_index("ix_pipeline_runs_created_at", table_name="pipeline_runs")
    op.drop_index("ix_pipeline_runs_status", table_name="pipeline_runs")
    op.drop_table("pipeline_runs")

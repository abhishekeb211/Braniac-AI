"""Initial schema — all core tables + TimescaleDB hypertable

Revision ID: 001
Revises: 
Create Date: 2026-05-05
"""

from alembic import op
import sqlalchemy as sa


revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Enable TimescaleDB extension ──────────────────────────────────────────
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;")

    # ── assets ────────────────────────────────────────────────────────────────
    op.create_table(
        "assets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("internal_symbol", sa.String(64), nullable=False),
        sa.Column("display_symbol", sa.String(32), nullable=False),
        sa.Column("asset_type", sa.String(32), nullable=False),
        sa.Column("exchange", sa.String(32), nullable=True),
        sa.Column("currency", sa.String(8), nullable=True),
        sa.Column("country", sa.String(4), nullable=True),
        sa.Column("yahoo_symbol", sa.String(32), nullable=True),
        sa.Column("ccxt_symbol", sa.String(32), nullable=True),
        sa.Column("coingecko_id", sa.String(64), nullable=True),
        sa.Column("isin", sa.String(12), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("internal_symbol"),
    )
    op.create_index("ix_assets_internal_symbol", "assets", ["internal_symbol"])
    op.create_index("ix_assets_asset_type", "assets", ["asset_type"])

    # ── ohlcv_bars ────────────────────────────────────────────────────────────
    op.create_table(
        "ohlcv_bars",
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("interval", sa.String(8), nullable=False, server_default="1d"),
        sa.Column("open", sa.Numeric(18, 6), nullable=True),
        sa.Column("high", sa.Numeric(18, 6), nullable=True),
        sa.Column("low", sa.Numeric(18, 6), nullable=True),
        sa.Column("close", sa.Numeric(18, 6), nullable=True),
        sa.Column("volume", sa.Numeric(24, 2), nullable=True),
        sa.Column("source", sa.String(32), nullable=False),
        sa.PrimaryKeyConstraint("time", "asset_id", "interval"),
    )

    # Convert ohlcv_bars to a TimescaleDB hypertable, partitioned by time
    op.execute(
        "SELECT create_hypertable('ohlcv_bars', 'time', if_not_exists => TRUE);"
    )


    # ── data_source_audit ─────────────────────────────────────────────────────
    op.create_table(
        "data_source_audit",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=True),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("provider_symbol", sa.String(64), nullable=False),
        sa.Column("data_type", sa.String(32), nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rows_fetched", sa.Integer(), nullable=True),
        sa.Column("rows_inserted", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_data_source_audit_asset_id", "data_source_audit", ["asset_id"])

    # ── features ──────────────────────────────────────────────────────────────
    op.create_table(
        "features",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("feature_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("feature_name", sa.String(64), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_features_asset_id", "features", ["asset_id"])
    op.create_index("ix_features_feature_date", "features", ["feature_date"])

    # ── predictions ───────────────────────────────────────────────────────────
    op.create_table(
        "predictions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("model_name", sa.String(64), nullable=False),
        sa.Column("model_version", sa.String(32), nullable=True),
        sa.Column("run_id", sa.String(64), nullable=True),
        sa.Column("split_id", sa.String(32), nullable=True),
        sa.Column("prediction_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("horizon_days", sa.Integer(), server_default="1"),
        sa.Column("direction_prob", sa.Float(), nullable=True),
        sa.Column("predicted_return", sa.Float(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_predictions_asset_id", "predictions", ["asset_id"])
    op.create_index("ix_predictions_prediction_date", "predictions", ["prediction_date"])

    # ── signals ───────────────────────────────────────────────────────────────
    op.create_table(
        "signals",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("prediction_id", sa.BigInteger(), sa.ForeignKey("predictions.id"), nullable=True),
        sa.Column("signal", sa.String(16), nullable=False),
        sa.Column("action_class", sa.String(8), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("risk_flags", sa.Text(), nullable=True),
        sa.Column("data_sources", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_signals_asset_id", "signals", ["asset_id"])

    # ── model_registry ────────────────────────────────────────────────────────
    op.create_table(
        "model_registry",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("model_name", sa.String(64), nullable=False),
        sa.Column("model_version", sa.String(32), nullable=False),
        sa.Column("asset_type", sa.String(32), nullable=False),
        sa.Column("mlflow_run_id", sa.String(64), nullable=True),
        sa.Column("artifact_uri", sa.Text(), nullable=True),
        sa.Column("accuracy", sa.Float(), nullable=True),
        sa.Column("f1_score", sa.Float(), nullable=True),
        sa.Column("sharpe_ratio", sa.Float(), nullable=True),
        sa.Column("max_drawdown", sa.Float(), nullable=True),
        sa.Column("win_rate", sa.Float(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="false"),
        sa.Column("trained_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_model_registry_model_name", "model_registry", ["model_name"])


def downgrade() -> None:
    op.drop_table("model_registry")
    op.drop_table("signals")
    op.drop_table("predictions")
    op.drop_table("features")
    op.drop_table("data_source_audit")
    op.drop_table("ohlcv_bars")
    op.drop_table("assets")

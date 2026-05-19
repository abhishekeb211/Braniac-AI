"""Expand schema — 13 new tables + ohlcv/audit column additions

Adds:
  - data_quality_checks
  - corporate_actions
  - technical_indicators (TimescaleDB hypertable)
  - pattern_events (TimescaleDB hypertable)
  - trading_setups
  - backtest_runs
  - backtest_trades
  - news_events
  - company_sources
  - event_impacts
  - chart_annotations
  - reports
  - audit_logs

Also extends:
  - ohlcv_bars: adjusted (bool), unadjusted_close (Numeric)
  - data_source_audit: rows_skipped, rows_failed, ingestion_status

Revision ID: 002
Revises: 001
Create Date: 2026-05-06
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Extend ohlcv_bars ─────────────────────────────────────────────────────
    op.add_column("ohlcv_bars", sa.Column("adjusted", sa.Boolean(), server_default="false", nullable=False))
    op.add_column("ohlcv_bars", sa.Column("unadjusted_close", sa.Numeric(18, 6), nullable=True))

    # ── Extend data_source_audit ──────────────────────────────────────────────
    op.add_column("data_source_audit", sa.Column("rows_skipped", sa.Integer(), nullable=True))
    op.add_column("data_source_audit", sa.Column("rows_failed", sa.Integer(), nullable=True))
    op.add_column("data_source_audit", sa.Column("ingestion_status", sa.String(16), nullable=True))
    # ingestion_status: success | partial | failed | skipped

    # ── data_quality_checks ───────────────────────────────────────────────────
    op.create_table(
        "data_quality_checks",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("check_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("exchange", sa.String(32), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        # status: clean | warning | failed | stale | incomplete | adjustment_pending
        sa.Column("issues", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("indicator_coverage", sa.Float(), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dqc_asset_id", "data_quality_checks", ["asset_id"])
    op.create_index("ix_dqc_check_date", "data_quality_checks", ["check_date"])
    op.create_index("ix_dqc_status", "data_quality_checks", ["status"])

    # ── corporate_actions ─────────────────────────────────────────────────────
    op.create_table(
        "corporate_actions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("action_type", sa.String(32), nullable=False),
        # action_type: split | bonus | dividend | rights | merger | delisting
        sa.Column("action_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("adjustment_factor", sa.Numeric(12, 6), nullable=True),
        sa.Column("dividend_amount", sa.Numeric(12, 4), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("applied", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("asset_id", "action_type", "action_date", name="uq_corporate_action"),
    )
    op.create_index("ix_ca_asset_id", "corporate_actions", ["asset_id"])
    op.create_index("ix_ca_action_date", "corporate_actions", ["action_date"])
    op.create_index("ix_ca_applied", "corporate_actions", ["applied"])

    # ── technical_indicators (TimescaleDB hypertable) ─────────────────────────
    op.create_table(
        "technical_indicators",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("indicator_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("timeframe", sa.String(8), nullable=False, server_default="1d"),
        sa.Column("available", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "asset_id", "indicator_date", "name", "timeframe",
            name="uq_technical_indicator",
        ),
    )
    op.create_index("ix_ti_asset_id", "technical_indicators", ["asset_id"])
    op.create_index("ix_ti_indicator_date", "technical_indicators", ["indicator_date"])
    op.create_index("ix_ti_name", "technical_indicators", ["name"])
    # Best-effort hypertable conversion. Keep migration non-fatal in environments
    # where Timescale constraints/index requirements are not met.
    op.execute(
        """
        DO $$
        BEGIN
            PERFORM create_hypertable('technical_indicators', 'indicator_date', if_not_exists => TRUE);
        EXCEPTION WHEN others THEN
            RAISE NOTICE 'Skipping hypertable conversion for technical_indicators: %', SQLERRM;
        END $$;
        """
    )

    # ── pattern_events (TimescaleDB hypertable) ───────────────────────────────
    op.create_table(
        "pattern_events",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pattern_type", sa.String(64), nullable=False),
        sa.Column("pattern_family", sa.String(32), nullable=False),
        # pattern_family: candlestick | chart | structural
        sa.Column("status", sa.String(16), nullable=False, server_default="forming"),
        # status: forming | confirmed | invalidated | expired
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("timeframe", sa.String(8), nullable=False, server_default="1d"),
        sa.Column("neckline_price", sa.Numeric(18, 6), nullable=True),
        sa.Column("invalidation_price", sa.Numeric(18, 6), nullable=True),
        sa.Column("target_price", sa.Numeric(18, 6), nullable=True),
        sa.Column("geometry", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pe_asset_id", "pattern_events", ["asset_id"])
    op.create_index("ix_pe_detected_at", "pattern_events", ["detected_at"])
    op.create_index("ix_pe_status", "pattern_events", ["status"])
    op.create_index("ix_pe_pattern_type", "pattern_events", ["pattern_type"])
    op.execute(
        """
        DO $$
        BEGIN
            PERFORM create_hypertable('pattern_events', 'detected_at', if_not_exists => TRUE);
        EXCEPTION WHEN others THEN
            RAISE NOTICE 'Skipping hypertable conversion for pattern_events: %', SQLERRM;
        END $$;
        """
    )

    # ── trading_setups ────────────────────────────────────────────────────────
    op.create_table(
        "trading_setups",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("pattern_event_id", sa.BigInteger(), sa.ForeignKey("pattern_events.id"), nullable=True),
        sa.Column("template_name", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="detected"),
        # status: detected | validated | rejected | watchlist_only | expired
        sa.Column("checklist_score", sa.Integer(), nullable=True),
        sa.Column("checklist_result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("star_rating", sa.Integer(), nullable=True),   # 0, 3, 5
        sa.Column("entry_price", sa.Numeric(18, 6), nullable=True),
        sa.Column("stop_loss", sa.Numeric(18, 6), nullable=True),
        sa.Column("target_1", sa.Numeric(18, 6), nullable=True),
        sa.Column("target_2", sa.Numeric(18, 6), nullable=True),
        sa.Column("target_3", sa.Numeric(18, 6), nullable=True),
        sa.Column("rrr", sa.Float(), nullable=True),
        sa.Column("invalidation_text", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ts_asset_id", "trading_setups", ["asset_id"])
    op.create_index("ix_ts_status", "trading_setups", ["status"])
    op.create_index("ix_ts_template_name", "trading_setups", ["template_name"])

    # ── backtest_runs ─────────────────────────────────────────────────────────
    op.create_table(
        "backtest_runs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("setup_id", sa.BigInteger(), sa.ForeignKey("trading_setups.id"), nullable=True),
        sa.Column("template_name", sa.String(64), nullable=False),
        sa.Column("symbol", sa.String(64), nullable=False),
        sa.Column("timeframe", sa.String(8), nullable=False, server_default="1d"),
        sa.Column("from_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("to_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        # status: pending | running | completed | failed
        sa.Column("metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("promote_eligible", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_br_template_name", "backtest_runs", ["template_name"])
    op.create_index("ix_br_symbol", "backtest_runs", ["symbol"])
    op.create_index("ix_br_status", "backtest_runs", ["status"])

    # ── backtest_trades ───────────────────────────────────────────────────────
    op.create_table(
        "backtest_trades",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.BigInteger(), sa.ForeignKey("backtest_runs.id"), nullable=False),
        sa.Column("entry_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("exit_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("entry_price", sa.Numeric(18, 6), nullable=False),
        sa.Column("exit_price", sa.Numeric(18, 6), nullable=True),
        sa.Column("direction", sa.String(8), nullable=False),  # long | short
        sa.Column("gross_pnl", sa.Float(), nullable=True),
        sa.Column("net_pnl", sa.Float(), nullable=True),       # after brokerage + slippage
        sa.Column("brokerage_cost", sa.Float(), nullable=True),
        sa.Column("slippage_cost", sa.Float(), nullable=True),
        sa.Column("hit_target", sa.Boolean(), nullable=True),
        sa.Column("hit_stop", sa.Boolean(), nullable=True),
        sa.Column("exit_reason", sa.String(32), nullable=True),  # target | stop | timeout
        sa.Column("signal_available_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bt_run_id", "backtest_trades", ["run_id"])
    op.create_index("ix_bt_entry_time", "backtest_trades", ["entry_time"])

    # ── news_events ───────────────────────────────────────────────────────────
    op.create_table(
        "news_events",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=True),
        sa.Column("internal_symbol", sa.String(64), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("headline", sa.Text(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("event_type", sa.String(64), nullable=True),
        # event_type: earnings | split | dividend | M&A | management | regulatory | macro | other
        sa.Column("sentiment", sa.String(16), nullable=True),  # positive | negative | neutral
        sa.Column("source_tier", sa.Integer(), nullable=True),  # 1=official, 2=tier2, 3=tier3, 4=unverified
        sa.Column("verified", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("content_rights_status", sa.String(32), nullable=True),
        # content_rights_status: rss_allowed | metadata_only | blocked | unknown
        sa.Column("ingested_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_url", name="uq_news_source_url"),
    )
    op.create_index("ix_ne_asset_id", "news_events", ["asset_id"])
    op.create_index("ix_ne_published_at", "news_events", ["published_at"])
    op.create_index("ix_ne_event_type", "news_events", ["event_type"])

    # ── company_sources ───────────────────────────────────────────────────────
    op.create_table(
        "company_sources",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("internal_symbol", sa.String(64), nullable=True),  # null = global source
        sa.Column("source_type", sa.String(32), nullable=False),
        # source_type: official_filing | rss | api | manual | brokerage
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("name", sa.String(128), nullable=True),
        sa.Column("license_type", sa.String(64), nullable=True),
        sa.Column("allowed_usage", sa.String(64), nullable=True),
        # allowed_usage: metadata_only | rss_allowed | full_content | blocked
        sa.Column("source_tier", sa.Integer(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cs_internal_symbol", "company_sources", ["internal_symbol"])

    # ── event_impacts ─────────────────────────────────────────────────────────
    op.create_table(
        "event_impacts",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("news_event_id", sa.BigInteger(), sa.ForeignKey("news_events.id"), nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=True),
        sa.Column("impact_close_pct_1d", sa.Float(), nullable=True),
        sa.Column("impact_close_pct_3d", sa.Float(), nullable=True),
        sa.Column("impact_close_pct_5d", sa.Float(), nullable=True),
        sa.Column("volume_spike_ratio", sa.Float(), nullable=True),
        sa.Column("gap_pct", sa.Float(), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("news_event_id", "asset_id", name="uq_event_impact"),
    )
    op.create_index("ix_ei_news_event_id", "event_impacts", ["news_event_id"])

    # ── chart_annotations ─────────────────────────────────────────────────────
    op.create_table(
        "chart_annotations",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("annotation_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("annotation_type", sa.String(64), nullable=False),
        # annotation_type: swing_high | swing_low | support | resistance | news_event | pattern_start | breakout
        sa.Column("value", sa.Numeric(18, 6), nullable=True),
        sa.Column("label", sa.String(128), nullable=True),
        sa.Column("extra_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ca2_asset_id", "chart_annotations", ["asset_id"])
    op.create_index("ix_ca2_annotation_date", "chart_annotations", ["annotation_date"])
    op.create_index("ix_ca2_annotation_type", "chart_annotations", ["annotation_type"])

    # ── reports ───────────────────────────────────────────────────────────────
    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("report_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("report_type", sa.String(64), nullable=False),
        # report_type: daily | weekly | backtest | backup | custom
        sa.Column("minio_key", sa.Text(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        # status: pending | completed | failed
        sa.Column("report_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reports_report_date", "reports", ["report_date"])
    op.create_index("ix_reports_report_type", "reports", ["report_type"])

    # ── audit_logs ────────────────────────────────────────────────────────────
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("entity_type", sa.String(64), nullable=True),
        sa.Column("entity_id", sa.String(64), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ip_addr", sa.String(45), nullable=True),
        sa.Column("outcome", sa.String(16), nullable=True),  # success | denied | error
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_al_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_al_action", "audit_logs", ["action"])
    op.create_index("ix_al_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("reports")
    op.drop_table("chart_annotations")
    op.drop_table("event_impacts")
    op.drop_table("company_sources")
    op.drop_table("news_events")
    op.drop_table("backtest_trades")
    op.drop_table("backtest_runs")
    op.drop_table("trading_setups")
    op.drop_table("pattern_events")
    op.drop_table("technical_indicators")
    op.drop_table("corporate_actions")
    op.drop_table("data_quality_checks")
    # Revert data_source_audit columns
    op.drop_column("data_source_audit", "ingestion_status")
    op.drop_column("data_source_audit", "rows_failed")
    op.drop_column("data_source_audit", "rows_skipped")
    # Revert ohlcv_bars columns
    op.drop_column("ohlcv_bars", "unadjusted_close")
    op.drop_column("ohlcv_bars", "adjusted")

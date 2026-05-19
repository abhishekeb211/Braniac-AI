"""
SQLAlchemy ORM models for all core tables.

Tables:
  assets              — symbol registry
  ohlcv_bars          — TimescaleDB hypertable (created via migration DDL)
  data_source_audit   — ingestion lineage
  data_quality_checks — per-symbol OHLCV quality results
  corporate_actions   — splits, bonuses, dividends
  technical_indicators— TimescaleDB hypertable for all indicators
  pattern_events      — TimescaleDB hypertable for chart/candlestick patterns
  trading_setups      — detected + validated trading setups
  backtest_runs       — setup backtest run metadata and metrics
  backtest_trades     — individual trades from a backtest run
  news_events         — news headlines with classification (no full text)
  company_sources     — approved news/data sources with rights info
  event_impacts       — measured price/volume reaction to news events
  chart_annotations   — swing points, S/R levels, news markers
  reports             — generated reports stored in MinIO
  audit_logs          — security and operational audit trail
  features            — computed feature store (legacy)
  predictions         — model outputs
  signals             — agent decision outputs
  model_registry      — MLflow-linked model metadata
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from market_ai.db.base import Base


class User(Base):
    """User accounts for JWT authentication and RBAC."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(128), unique=True, nullable=True, index=True)
    hashed_password = Column(String(128), nullable=False)
    role = Column(String(32), nullable=False, default="user")  # admin | user | read-only
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    audit_logs = relationship("AuditLog", back_populates="user", lazy="dynamic")
    sessions = relationship("UserSession", back_populates="user", lazy="dynamic")
    preference = relationship("UserPreference", back_populates="user", uselist=False)


class UserSession(Base):
    """Persistent login sessions used for session management and revocation."""

    __tablename__ = "user_sessions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    session_token_id = Column(String(64), nullable=False, unique=True, index=True)
    user_agent = Column(Text, nullable=True)
    ip_addr = Column(String(45), nullable=True)
    issued_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    last_seen_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    user = relationship("User", back_populates="sessions")


class UserPreference(Base):
    """User profile and platform preferences for personalized defaults."""

    __tablename__ = "user_preferences"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True, index=True)
    display_name = Column(String(128), nullable=True)
    default_market = Column(String(32), nullable=True)
    default_instrument_type = Column(String(32), nullable=True)
    theme = Column(String(16), nullable=False, default="light")
    default_chart_timeframe = Column(String(8), nullable=False, default="1d")
    default_order_quantity = Column(Integer, nullable=False, default=1)
    default_order_type = Column(String(32), nullable=False, default="limit")
    notification_preferences = Column(JSONB, nullable=True)
    saved_layout = Column(JSONB, nullable=True)
    watchlist_sync_enabled = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    user = relationship("User", back_populates="preference")


class Asset(Base):
    __tablename__ = "assets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    internal_symbol = Column(String(64), unique=True, nullable=False, index=True)
    display_symbol = Column(String(32), nullable=False)
    asset_type = Column(String(32), nullable=False, index=True)  # equity_us | equity_india | crypto | index …
    exchange = Column(String(32))
    currency = Column(String(8))
    country = Column(String(4))

    # Per-provider symbols
    yahoo_symbol = Column(String(32))
    ccxt_symbol = Column(String(32))
    coingecko_id = Column(String(64))
    isin = Column(String(12))
    zerodha_token = Column(BigInteger)
    angel_token = Column(String(32))

    # Instrument-master metadata for exchange-specific validation and analytics.
    lot_size = Column(Integer, nullable=True)
    tick_size = Column(Numeric(12, 6), nullable=True)
    expiry = Column(Date, nullable=True)
    strike_price = Column(Numeric(18, 6), nullable=True)
    option_type = Column(String(8), nullable=True)  # call | put
    sector = Column(String(64), nullable=True)
    index_membership = Column(String(128), nullable=True)
    trading_status = Column(String(16), nullable=False, default="active", server_default="active")

    active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    # Relationships
    ohlcv_bars = relationship("OhlcvBar", back_populates="asset", lazy="dynamic")
    audits = relationship("DataSourceAudit", back_populates="asset", lazy="dynamic")
    features = relationship("Feature", back_populates="asset", lazy="dynamic")
    predictions = relationship("Prediction", back_populates="asset", lazy="dynamic")
    signals = relationship("Signal", back_populates="asset", lazy="dynamic")


class Watchlist(Base):
    """User watchlists for grouped monitoring of instruments."""

    __tablename__ = "watchlists"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    name = Column(String(64), nullable=False)
    is_default = Column(Boolean, nullable=False, default=False, server_default="false")
    cloud_sync_enabled = Column(Boolean, nullable=False, default=True, server_default="true")
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_watchlist_user_name"),
    )

    user = relationship("User")
    items = relationship("WatchlistItem", back_populates="watchlist", lazy="dynamic", cascade="all, delete-orphan")


class WatchlistItem(Base):
    """Items inside a user watchlist with explicit order."""

    __tablename__ = "watchlist_items"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    watchlist_id = Column(BigInteger, ForeignKey("watchlists.id"), nullable=False, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    position = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("watchlist_id", "asset_id", name="uq_watchlist_item_asset"),
    )

    watchlist = relationship("Watchlist", back_populates="items")
    asset = relationship("Asset")


class OhlcvBar(Base):
    """
    Primary OHLCV price store.
    Converted to a TimescaleDB hypertable by the Alembic migration.
    Primary key is (asset_id, time, interval) to allow multiple timeframes.
    """

    __tablename__ = "ohlcv_bars"

    asset_id = Column(Integer, ForeignKey("assets.id"), primary_key=True, nullable=False, index=True)
    time = Column(DateTime(timezone=True), primary_key=True, nullable=False, index=True)
    interval = Column(String(8), primary_key=True, nullable=False, default="1d")  # 1m, 5m, 1h, 1d
    open = Column(Numeric(18, 6))
    high = Column(Numeric(18, 6))
    low = Column(Numeric(18, 6))
    close = Column(Numeric(18, 6))
    volume = Column(Numeric(24, 2))
    source = Column(String(32), nullable=False)  # yfinance | ccxt | bse_bhavcopy …
    adjusted = Column(Boolean, default=False, nullable=False)
    unadjusted_close = Column(Numeric(18, 6), nullable=True)

    asset = relationship("Asset", back_populates="ohlcv_bars")


class DataSourceAudit(Base):
    """Tracks every ingestion run for full data lineage."""

    __tablename__ = "data_source_audit"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True, index=True)
    source = Column(String(32), nullable=False)
    provider_symbol = Column(String(64), nullable=False)
    data_type = Column(String(32), nullable=False)  # ohlcv | metadata | sentiment …
    start_time = Column(DateTime(timezone=True))
    end_time = Column(DateTime(timezone=True))
    rows_fetched = Column(Integer)
    rows_inserted = Column(Integer)
    rows_skipped = Column(Integer)
    rows_failed = Column(Integer)
    ingestion_status = Column(String(16))  # success | partial | failed | skipped
    status = Column(String(16), nullable=False)  # success | mismatch | error | validated
    error_message = Column(Text)
    fetched_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    asset = relationship("Asset", back_populates="audits")


class Feature(Base):
    """Computed feature rows per asset per date."""

    __tablename__ = "features"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    feature_date = Column(DateTime(timezone=True), nullable=False, index=True)
    feature_name = Column(String(64), nullable=False)
    value = Column(Float)
    computed_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("asset_id", "feature_date", "feature_name", name="uq_feature_snapshot"),
    )

    asset = relationship("Asset", back_populates="features")


class Prediction(Base):
    """Model output — one row per asset × model × run."""

    __tablename__ = "predictions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    model_name = Column(String(64), nullable=False)
    model_version = Column(String(32))
    run_id = Column(String(64))           # MLflow run ID
    split_id = Column(String(32))         # walk-forward split identifier
    prediction_date = Column(DateTime(timezone=True), nullable=False, index=True)
    horizon_days = Column(Integer, default=1)
    direction_prob = Column(Float)        # P(up)
    predicted_return = Column(Float)
    confidence = Column(Float)
    input_hash = Column(String(64), nullable=True, index=True)
    pipeline_run_id = Column(String(36), ForeignKey("pipeline_runs.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "asset_id",
            "model_name",
            "model_version",
            "prediction_date",
            "horizon_days",
            "input_hash",
            name="uq_prediction_snapshot",
        ),
    )

    asset = relationship("Asset", back_populates="predictions")
    pipeline_run = relationship("PipelineRun")


class Signal(Base):
    """
    Research signal — every row has a mandatory evidence chain (Phase 8).
    Fields added in migration 003: timeframe, direction, entry/SL/target prices,
    rrr, invalidation_text, trigger_reason, evidence (JSONB), score_components (JSONB),
    rejection_reason, data_quality_state, event_risk_flag, pattern_event_id, setup_id.
    """

    __tablename__ = "signals"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    prediction_id = Column(BigInteger, ForeignKey("predictions.id"), nullable=True)
    signal = Column(String(16), nullable=False)       # BUY | SELL | HOLD | AVOID
    action_class = Column(String(8), nullable=False)  # PASS | WARN | REJECT
    confidence = Column(Float)
    explanation = Column(Text)
    risk_flags = Column(Text)      # JSON array serialized as text
    data_sources = Column(Text)    # JSON array serialized as text

    # ── Phase 8: full evidence trail ──────────────────────────────────────────
    timeframe = Column(String(8), nullable=False, server_default="1d")
    direction = Column(String(8), nullable=True)      # BUY | SELL | NEUTRAL
    entry_price = Column(Numeric(18, 6), nullable=True)
    stop_loss = Column(Numeric(18, 6), nullable=True)
    target_1 = Column(Numeric(18, 6), nullable=True)
    target_2 = Column(Numeric(18, 6), nullable=True)
    target_3 = Column(Numeric(18, 6), nullable=True)
    rrr = Column(Float, nullable=True)                # risk-reward ratio
    invalidation_text = Column(Text, nullable=True)
    trigger_reason = Column(Text, nullable=True)
    evidence = Column(JSONB, nullable=True)           # complete evidence chain
    score_components = Column(JSONB, nullable=True)   # per-component scores
    rejection_reason = Column(Text, nullable=True)
    data_quality_state = Column(String(32), nullable=True)
    event_risk_flag = Column(Boolean, default=False, nullable=False, server_default="false")
    pattern_event_id = Column(BigInteger, ForeignKey("pattern_events.id"), nullable=True)
    setup_id = Column(BigInteger, ForeignKey("trading_setups.id"), nullable=True)
    input_hash = Column(String(64), nullable=True, index=True)
    signal_as_of = Column(DateTime(timezone=True), nullable=True, index=True)
    pipeline_run_id = Column(String(36), ForeignKey("pipeline_runs.id"), nullable=True, index=True)
    # ─────────────────────────────────────────────────────────────────────────

    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("asset_id", "timeframe", "signal_as_of", "input_hash", name="uq_signal_snapshot"),
    )

    asset = relationship("Asset", back_populates="signals")
    pattern_event = relationship("PatternEvent")
    setup = relationship("TradingSetup")
    pipeline_run = relationship("PipelineRun")


class ModelRegistry(Base):
    """MLflow-linked model metadata."""

    __tablename__ = "model_registry"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_name = Column(String(64), nullable=False, index=True)
    model_version = Column(String(32), nullable=False)
    asset_type = Column(String(32), nullable=False)   # equity_us | equity_india | crypto …
    mlflow_run_id = Column(String(64))
    artifact_uri = Column(Text)
    accuracy = Column(Float)
    f1_score = Column(Float)
    sharpe_ratio = Column(Float)
    max_drawdown = Column(Float)
    win_rate = Column(Float)
    is_active = Column(Boolean, default=False)
    trained_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)


class PipelineRun(Base):
    """Coordinated single-run batch execution record."""

    __tablename__ = "pipeline_runs"

    id = Column(String(36), primary_key=True)
    trigger = Column(String(32), nullable=False, default="api")
    status = Column(String(16), nullable=False, default="queued", index=True)
    requested_symbols = Column(JSONB, nullable=True)
    requested_stages = Column(JSONB, nullable=True)
    force_recompute = Column(Boolean, default=False, nullable=False)
    freshness_minutes = Column(Integer, default=1440, nullable=False)
    include_intraday = Column(Boolean, default=False, nullable=False)
    generate_report = Column(Boolean, default=True, nullable=False)
    total_assets = Column(Integer, default=0, nullable=False)
    processed_assets = Column(Integer, default=0, nullable=False)
    rows_inserted = Column(Integer, default=0, nullable=False)
    rows_reused = Column(Integer, default=0, nullable=False)
    rows_skipped = Column(Integer, default=0, nullable=False)
    failure_count = Column(Integer, default=0, nullable=False)
    progress_pct = Column(Float, default=0.0, nullable=False)
    run_metadata = Column(JSONB, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False, index=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    asset_results = relationship("PipelineAssetResult", back_populates="run", lazy="dynamic")


class PipelineAssetResult(Base):
    """Per-asset, per-stage result within a PipelineRun."""

    __tablename__ = "pipeline_asset_results"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(String(36), ForeignKey("pipeline_runs.id"), nullable=False, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True, index=True)
    symbol = Column(String(64), nullable=True, index=True)
    stage = Column(String(32), nullable=False, index=True)
    status = Column(String(16), nullable=False, index=True)
    input_hash = Column(String(64), nullable=True, index=True)
    output_ids = Column(JSONB, nullable=True)
    rows_inserted = Column(Integer, default=0, nullable=False)
    rows_reused = Column(Integer, default=0, nullable=False)
    rows_skipped = Column(Integer, default=0, nullable=False)
    freshness_state = Column(String(32), nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("run_id", "asset_id", "stage", name="uq_pipeline_asset_stage"),
    )

    run = relationship("PipelineRun", back_populates="asset_results")
    asset = relationship("Asset")


# ── New tables added in migration 002 ─────────────────────────────────────────

class DataQualityCheck(Base):
    """Per-symbol OHLCV quality check result, written after every ingestion."""

    __tablename__ = "data_quality_checks"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    check_date = Column(DateTime(timezone=True), nullable=False, index=True)
    exchange = Column(String(32), nullable=True)
    status = Column(String(32), nullable=False, index=True)
    # status: clean | warning | failed | stale | incomplete | adjustment_pending
    issues = Column(JSONB, nullable=True)
    indicator_coverage = Column(Float, nullable=True)
    checked_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    asset = relationship("Asset")


class CorporateAction(Base):
    """Corporate action events (splits, bonuses, dividends)."""

    __tablename__ = "corporate_actions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    action_type = Column(String(32), nullable=False)
    # action_type: split | bonus | dividend | rights | merger | delisting
    action_date = Column(DateTime(timezone=True), nullable=False, index=True)
    adjustment_factor = Column(Numeric(12, 6), nullable=True)
    dividend_amount = Column(Numeric(12, 4), nullable=True)
    details = Column(JSONB, nullable=True)
    applied = Column(Boolean, default=False, nullable=False, index=True)
    applied_at = Column(DateTime(timezone=True), nullable=True)
    source = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("asset_id", "action_type", "action_date", name="uq_corporate_action"),
    )

    asset = relationship("Asset")


class TechnicalIndicator(Base):
    """
    Single indicator value per asset × date × name × timeframe.
    TimescaleDB hypertable partitioned on indicator_date.
    Unique constraint prevents duplicate computation.
    """

    __tablename__ = "technical_indicators"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    indicator_date = Column(DateTime(timezone=True), nullable=False, index=True)
    name = Column(String(64), nullable=False, index=True)
    value = Column(Float, nullable=True)
    timeframe = Column(String(8), nullable=False, default="1d")
    available = Column(Boolean, default=True, nullable=False)
    computed_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("asset_id", "indicator_date", "name", "timeframe", name="uq_technical_indicator"),
    )

    asset = relationship("Asset")


class PatternEvent(Base):
    """
    Detected chart or candlestick pattern with lifecycle status.
    TimescaleDB hypertable partitioned on detected_at.
    """

    __tablename__ = "pattern_events"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    detected_at = Column(DateTime(timezone=True), nullable=False, index=True)
    pattern_type = Column(String(64), nullable=False, index=True)
    pattern_family = Column(String(32), nullable=False)
    # pattern_family: candlestick | chart | structural
    status = Column(String(16), nullable=False, default="forming", index=True)
    # status: forming | confirmed | invalidated | expired
    confidence = Column(Float, nullable=True)
    timeframe = Column(String(8), nullable=False, default="1d")
    neckline_price = Column(Numeric(18, 6), nullable=True)
    invalidation_price = Column(Numeric(18, 6), nullable=True)
    target_price = Column(Numeric(18, 6), nullable=True)
    geometry = Column(JSONB, nullable=True)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    invalidated_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    asset = relationship("Asset")


class TradingSetup(Base):
    """Detected and optionally validated trading setup instance."""

    __tablename__ = "trading_setups"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    pattern_event_id = Column(BigInteger, ForeignKey("pattern_events.id"), nullable=True)
    template_name = Column(String(64), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="detected", index=True)
    # status: detected | validated | rejected | watchlist_only | expired
    checklist_score = Column(Integer, nullable=True)
    checklist_result = Column(JSONB, nullable=True)
    star_rating = Column(Integer, nullable=True)   # 0, 3, 5
    entry_price = Column(Numeric(18, 6), nullable=True)
    stop_loss = Column(Numeric(18, 6), nullable=True)
    target_1 = Column(Numeric(18, 6), nullable=True)
    target_2 = Column(Numeric(18, 6), nullable=True)
    target_3 = Column(Numeric(18, 6), nullable=True)
    rrr = Column(Float, nullable=True)
    position_size = Column(Numeric(18, 6), nullable=True)
    invalidation_text = Column(Text, nullable=True)
    confidence = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    event_risk_flag = Column(Boolean, default=False, nullable=False, server_default="false")

    asset = relationship("Asset")
    pattern_event = relationship("PatternEvent")
    backtest_runs = relationship("BacktestRun", back_populates="setup", lazy="dynamic")


class BacktestRun(Base):
    """Metadata and aggregate metrics for a setup backtest run."""

    __tablename__ = "backtest_runs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    setup_id = Column(BigInteger, ForeignKey("trading_setups.id"), nullable=True)
    template_name = Column(String(64), nullable=False, index=True)
    symbol = Column(String(64), nullable=False, index=True)
    timeframe = Column(String(8), nullable=False, default="1d")
    from_date = Column(DateTime(timezone=True), nullable=False)
    to_date = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(16), nullable=False, default="pending", index=True)
    # status: pending | running | completed | failed
    metrics = Column(JSONB, nullable=True)
    promote_eligible = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    setup = relationship("TradingSetup", back_populates="backtest_runs")
    trades = relationship("BacktestTrade", back_populates="run", lazy="dynamic")


class BacktestTrade(Base):
    """Individual simulated trade from a backtest run."""

    __tablename__ = "backtest_trades"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, ForeignKey("backtest_runs.id"), nullable=False, index=True)
    entry_time = Column(DateTime(timezone=True), nullable=False, index=True)
    exit_time = Column(DateTime(timezone=True), nullable=True)
    entry_price = Column(Numeric(18, 6), nullable=False)
    exit_price = Column(Numeric(18, 6), nullable=True)
    direction = Column(String(8), nullable=False)   # long | short
    gross_pnl = Column(Float, nullable=True)
    net_pnl = Column(Float, nullable=True)          # after brokerage + slippage
    brokerage_cost = Column(Float, nullable=True)
    slippage_cost = Column(Float, nullable=True)
    hit_target = Column(Boolean, nullable=True)
    hit_stop = Column(Boolean, nullable=True)
    exit_reason = Column(String(32), nullable=True)  # target | stop | timeout
    signal_available_at = Column(DateTime(timezone=True), nullable=True)

    run = relationship("BacktestRun", back_populates="trades")


class NewsEvent(Base):
    """
    News event with classification. No full article text is stored — only headline + source URL.
    Complies with fair-use / RSS metadata-only policy.
    """

    __tablename__ = "news_events"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True, index=True)
    internal_symbol = Column(String(64), nullable=True)
    source_url = Column(Text, nullable=False, unique=True)
    headline = Column(Text, nullable=False)
    published_at = Column(DateTime(timezone=True), nullable=True, index=True)
    event_type = Column(String(64), nullable=True, index=True)
    # event_type: earnings | split | dividend | M&A | management | regulatory | macro | other
    sentiment = Column(String(16), nullable=True)    # positive | negative | neutral
    source_tier = Column(Integer, nullable=True)     # 1=official, 2=tier2, 3=tier3, 4=unverified
    verified = Column(Boolean, default=False, nullable=False)
    content_rights_status = Column(String(32), nullable=True)
    # rss_allowed | metadata_only | blocked | unknown
    ingested_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    asset = relationship("Asset")
    impacts = relationship("EventImpact", back_populates="news_event", lazy="dynamic")


class CompanySource(Base):
    """Registered news/data sources with license tier and usage rights."""

    __tablename__ = "company_sources"

    id = Column(Integer, primary_key=True, autoincrement=True)
    internal_symbol = Column(String(64), nullable=True, index=True)  # null = global source
    source_type = Column(String(32), nullable=False)
    # source_type: official_filing | rss | api | manual | brokerage
    url = Column(Text, nullable=False)
    name = Column(String(128), nullable=True)
    license_type = Column(String(64), nullable=True)
    allowed_usage = Column(String(64), nullable=True)
    # allowed_usage: metadata_only | rss_allowed | full_content | blocked
    source_tier = Column(Integer, nullable=True)
    active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)


class EventImpact(Base):
    """Measured price/volume reaction to a news event (backward-looking only)."""

    __tablename__ = "event_impacts"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    news_event_id = Column(BigInteger, ForeignKey("news_events.id"), nullable=False, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True)
    impact_close_pct_1d = Column(Float, nullable=True)
    impact_close_pct_3d = Column(Float, nullable=True)
    impact_close_pct_5d = Column(Float, nullable=True)
    volume_spike_ratio = Column(Float, nullable=True)
    gap_pct = Column(Float, nullable=True)
    calculated_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("news_event_id", "asset_id", name="uq_event_impact"),
    )

    news_event = relationship("NewsEvent", back_populates="impacts")


class ChartAnnotation(Base):
    """Swing points, support/resistance, news markers, and pattern geometry stored per asset."""

    __tablename__ = "chart_annotations"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    annotation_date = Column(DateTime(timezone=True), nullable=False, index=True)
    annotation_type = Column(String(64), nullable=False, index=True)
    # annotation_type: swing_high | swing_low | support | resistance | news_event | pattern_start | breakout
    value = Column(Numeric(18, 6), nullable=True)
    label = Column(String(128), nullable=True)
    extra_data = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    asset = relationship("Asset")


class Report(Base):
    """Generated report metadata; file stored in MinIO."""

    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    report_date = Column(DateTime(timezone=True), nullable=False, index=True)
    report_type = Column(String(64), nullable=False, index=True)
    # report_type: daily | weekly | backtest | backup | custom
    minio_key = Column(Text, nullable=True)
    status = Column(String(16), nullable=False, default="pending")
    # status: pending | completed | failed
    report_metadata = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)


class AuditLog(Base):
    """Security and operational audit trail for all protected actions."""

    __tablename__ = "audit_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    action = Column(String(128), nullable=False, index=True)
    entity_type = Column(String(64), nullable=True)
    entity_id = Column(String(64), nullable=True)
    payload = Column(JSONB, nullable=True)
    ip_addr = Column(String(45), nullable=True)
    outcome = Column(String(16), nullable=True)   # success | denied | error
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False, index=True)

    user = relationship("User", back_populates="audit_logs")


class HumanApproval(Base):
    """
    Formal Human Review Workflow & Governance Queue.
    States: draft -> tested -> reviewed -> approved -> active -> retired
    """

    __tablename__ = "human_approvals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    item_type = Column(String(64), nullable=False, index=True)
    # item_type: setup_template | setup_promotion | model_promotion | news_source | official_source | signal_rule | risk_threshold | data_vendor | public_release
    item_identifier = Column(String(128), nullable=False, index=True)
    status = Column(String(16), nullable=False, default="draft")
    # status: draft | tested | reviewed | approved | active | retired
    requested_by = Column(String(64), nullable=True)
    reviewed_by = Column(String(64), nullable=True)
    payload = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)


class AutomationRule(Base):
    """
    No-code automation rules (e.g., alert or order triggers based on conditions).
    """

    __tablename__ = "automation_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    name = Column(String(128), nullable=False)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    trigger_type = Column(String(64), nullable=False)  # price_cross | indicator_condition | pnl_level | scanner_result
    trigger_config = Column(JSONB, nullable=False)     # e.g., {"indicator": "rsi_14", "operator": "gt", "value": 70}
    action_type = Column(String(64), nullable=False)   # alert | order | webhook
    action_config = Column(JSONB, nullable=False)      # e.g., {"side": "BUY", "qty": 10}
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    asset = relationship("Asset")


class Bot(Base):
    """
    Trading bot instances (e.g., Grid, DCA, Signal, Rebalancing).
    """

    __tablename__ = "bots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    name = Column(String(128), nullable=False)
    bot_type = Column(String(64), nullable=False)      # grid | dca | signal | alert_to_order | rebalancing | strategy
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="paused")  # running | paused | stopped | error
    config = Column(JSONB, nullable=False)             # e.g., {"grid_levels": 10, "upper_price": 150.0, "lower_price": 100.0}
    safety_settings = Column(JSONB, nullable=False)    # e.g., {"daily_order_limit": 20, "max_loss_limit": 500.0}
    current_state = Column(JSONB, nullable=True)       # e.g., {"positions": [], "total_loss_today": 0.0, "orders_count_today": 0}
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    asset = relationship("Asset")


class BotLog(Base):
    """
    Audit and execution logs for bots and automation rules.
    """

    __tablename__ = "bot_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    bot_id = Column(Integer, ForeignKey("bots.id"), nullable=True, index=True)
    rule_id = Column(Integer, ForeignKey("automation_rules.id"), nullable=True, index=True)
    log_type = Column(String(32), nullable=False)       # info | warning | error | order_placed | order_filled | safety_trigger
    message = Column(Text, nullable=False)
    payload = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False, index=True)

    bot = relationship("Bot")
    rule = relationship("AutomationRule")


class OrderTicket(Base):
    """User order book entries for the order management system."""

    __tablename__ = "orders"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    side = Column(String(4), nullable=False)  # BUY | SELL
    quantity = Column(Integer, nullable=False)
    order_type = Column(String(32), nullable=False)  # market | limit | stop_loss_market | stop_loss_limit
    product_type = Column(String(16), nullable=False, default="delivery")
    validity = Column(String(16), nullable=False, default="DAY")
    disclosed_quantity = Column(Integer, nullable=True)
    price = Column(Numeric(18, 6), nullable=True)
    trigger_price = Column(Numeric(18, 6), nullable=True)
    status = Column(String(16), nullable=False, default="PENDING")  # PENDING | EXECUTED | CANCELLED | REJECTED
    average_price = Column(Numeric(18, 6), nullable=True)
    filled_quantity = Column(Integer, nullable=False, default=0)
    remaining_quantity = Column(Integer, nullable=False, default=0)
    rejection_reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)
    executed_at = Column(DateTime(timezone=True), nullable=True)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User")
    asset = relationship("Asset")
    executions = relationship("OrderExecution", back_populates="order", cascade="all, delete-orphan", lazy="dynamic")


class OrderExecution(Base):
    """Executed trades arising from order book fills."""

    __tablename__ = "order_trades"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    order_id = Column(BigInteger, ForeignKey("orders.id"), nullable=False, index=True)
    trade_price = Column(Numeric(18, 6), nullable=False)
    trade_quantity = Column(Integer, nullable=False)
    trade_time = Column(DateTime(timezone=True), default=func.now(), nullable=False, index=True)
    side = Column(String(4), nullable=False)
    symbol_snapshot = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    order = relationship("OrderTicket", back_populates="executions")


class OptionChainSnapshot(Base):
    """Point-in-time option chain quote and analytics snapshot."""

    __tablename__ = "option_chain_snapshots"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    underlying_asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    option_asset_id = Column(Integer, ForeignKey("assets.id"), nullable=True, index=True)
    underlying_symbol = Column(String(64), nullable=False, index=True)
    expiry = Column(Date, nullable=False, index=True)
    strike_price = Column(Numeric(18, 6), nullable=False, index=True)
    option_type = Column(String(4), nullable=False, index=True)  # call | put
    last_price = Column(Numeric(18, 6), nullable=True)
    bid = Column(Numeric(18, 6), nullable=True)
    ask = Column(Numeric(18, 6), nullable=True)
    volume = Column(Numeric(24, 2), nullable=True)
    open_interest = Column(Numeric(24, 2), nullable=True)
    change_in_oi = Column(Numeric(24, 2), nullable=True)
    implied_volatility = Column(Float, nullable=True)
    delta = Column(Float, nullable=True)
    gamma = Column(Float, nullable=True)
    theta = Column(Float, nullable=True)
    vega = Column(Float, nullable=True)
    rho = Column(Float, nullable=True)
    underlying_price = Column(Numeric(18, 6), nullable=True)
    data_source = Column(String(32), nullable=False, default="internal")
    snapshot_at = Column(DateTime(timezone=True), default=func.now(), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    underlying = relationship("Asset", foreign_keys=[underlying_asset_id])
    option_asset = relationship("Asset", foreign_keys=[option_asset_id])


class OptionStrategy(Base):
    """Saved multi-leg options strategy."""

    __tablename__ = "option_strategies"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    underlying_symbol = Column(String(64), nullable=False, index=True)
    template_name = Column(String(64), nullable=True, index=True)
    status = Column(String(16), nullable=False, default="saved", index=True)
    scenario = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    user = relationship("User")
    legs = relationship("OptionStrategyLeg", back_populates="strategy", cascade="all, delete-orphan", lazy="dynamic")


class OptionStrategyLeg(Base):
    """Single leg inside a saved option strategy."""

    __tablename__ = "option_strategy_legs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    strategy_id = Column(BigInteger, ForeignKey("option_strategies.id"), nullable=False, index=True)
    option_type = Column(String(4), nullable=False)
    side = Column(String(4), nullable=False)  # BUY | SELL
    strike_price = Column(Numeric(18, 6), nullable=False)
    expiry = Column(Date, nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    premium = Column(Numeric(18, 6), nullable=False)
    delta = Column(Float, nullable=True)
    gamma = Column(Float, nullable=True)
    theta = Column(Float, nullable=True)
    vega = Column(Float, nullable=True)
    rho = Column(Float, nullable=True)
    leg_index = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    strategy = relationship("OptionStrategy", back_populates="legs")


class AdvancedOrderWorkflow(Base):
    """Persistent workflow envelope for advanced order features."""

    __tablename__ = "advanced_order_workflows"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    workflow_key = Column(String(64), nullable=False, unique=True, index=True)
    workflow_type = Column(String(32), nullable=False, index=True)
    status = Column(String(16), nullable=False, default="PENDING")  # PENDING | ACTIVE | EXECUTED | PARTIAL | CANCELLED | FAILED
    payload = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    user = relationship("User")
    legs = relationship("AdvancedOrderLeg", back_populates="workflow", cascade="all, delete-orphan", lazy="dynamic")


class AdvancedOrderLeg(Base):
    """Order mapping and state per advanced workflow leg."""

    __tablename__ = "advanced_order_legs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    workflow_id = Column(BigInteger, ForeignKey("advanced_order_workflows.id"), nullable=False, index=True)
    order_id = Column(BigInteger, ForeignKey("orders.id"), nullable=True, index=True)
    leg_label = Column(String(32), nullable=False, default="LEG")
    leg_index = Column(Integer, nullable=False, default=0)
    status = Column(String(16), nullable=False, default="PENDING")
    payload = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("workflow_id", "leg_index", name="uq_advanced_workflow_leg_index"),
    )

    workflow = relationship("AdvancedOrderWorkflow", back_populates="legs")
    order = relationship("OrderTicket")


class PaperTrade(Base):
    """
    Simulated live paper trades triggered by bots with Agentic AI reasoning.
    """

    __tablename__ = "paper_trades"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    bot_id = Column(Integer, ForeignKey("bots.id"), nullable=False, index=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True)
    direction = Column(String(8), nullable=False)   # BUY | SELL
    entry_price = Column(Numeric(18, 6), nullable=False)
    exit_price = Column(Numeric(18, 6), nullable=True)
    points_pnl = Column(Float, default=0.0, nullable=False)
    reasoning = Column(Text, nullable=False)
    status = Column(String(16), default="OPEN", nullable=False)  # OPEN | CLOSED
    risk_profile = Column(String(32), default="LOW_RISK", nullable=False)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    closed_at = Column(DateTime(timezone=True), nullable=True)

    bot = relationship("Bot")
    asset = relationship("Asset")




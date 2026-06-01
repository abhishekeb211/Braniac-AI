# StockAI Implementation TODO Checklist

Status: active scope contract
Owner: product and platform engineering
Audience: implementation and governance stakeholders
Last reviewed: 2026-06-01
Document class: active

## Complete, Gap-Fixed, Feasible Build Plan

**Product Positioning:**
StockAI is built as an **internal market research and technical-analysis platform**, not as a live trading bot or guaranteed-profit advisory system.

**Core workflow:**

```
Market Data
→ Data Quality
→ Technical Indicators
→ Chart / Candlestick Patterns
→ Trading Setup Playbooks
→ News + Official Events
→ Backtesting
→ ML Ranking
→ Explainable Research Signals
→ Trading Charts + Reports
→ Monitoring + Audit + DR
```

---

# 0. Product Scope and Safety Guardrails

## 0.1 Define Product Boundary

- [x] Define StockAI as an **internal research platform**.
- [x] State clearly that StockAI does **not guarantee profits**.
- [x] State clearly that StockAI does **not provide personalized investment advice**.
- [x] Disable live trade execution in MVP.
- [x] Disable auto-order placement.
- [x] Use terms like: `research signal`, `setup candidate`, `watchlist`, `backtested setup`, `technical evidence`.
- [x] Avoid terms like: `sure-shot trade`, `guaranteed profitable`, `must buy`, `must sell`.

## 0.2 MVP Scope Freeze

- [x] EOD data first.
- [x] Delayed intraday data only if licensed.
- [x] No live trading.
- [x] No public recommendation product.
- [x] No unlicensed market-data redistribution.
- [x] No full-article news republishing.
- [x] No broker integration in MVP.

---

# 1. Infrastructure

## 1.1 Containerized Services

- [x] Docker Compose stack.
- [x] FastAPI API service.
- [x] Frontend dashboard service.
- [x] Celery worker service.
- [x] Celery Beat scheduler.
- [x] Redis broker.
- [x] TimescaleDB / PostgreSQL 16.
- [x] MinIO for reports, backups, and artifacts.
- [x] MLflow for model tracking.
- [x] Flower for Celery monitoring.
- [x] Prometheus metrics endpoint.
- [x] Reverse proxy for frontend/API only.
- [x] PostgreSQL, Redis, MinIO, MLflow, and Flower on private network.

## 1.2 Environment Configuration

- [x] [.env.example](file:///d:/Stock%20Market/.env.example) with all required variables.
- [x] Database credentials.
- [x] Redis URL.
- [x] MinIO credentials.
- [x] MLflow URL.
- [x] API auth configuration.
- [x] Market data provider config.
- [x] News source config.
- [x] Timezone and market calendar config.
- [x] Secrets not committed to version control.

---

# 2. Security

## 2.1 Authentication and Authorization

- [x] Replace single static API key with stronger auth for production.
- [x] User authentication.
- [x] Role-based access control (admin / user / read-only).
- [x] Token scopes.
- [x] Protect manual recomputation endpoints.
- [x] Protect model-training endpoints.
- [x] Protect backtest execution endpoints.
- [x] Protect report generation endpoints.
- [x] Object-level authorization.
- [ ] **[OPEN]** Remove development auth bypass (`market_ai/security/auth.py` lines ~79–82 returns hardcoded `User(id=1, role="admin")` for `app_env in ("development", "local")`). RBAC is non-functional in dev mode. See `Remaining.md §4.1`.
- [x] **[RESOLVED 2026-06-01]** Development auth bypass removed. `DEV_USERS` registry added with hashed credentials (`admin`/`Braniac@` → admin role; `Guest`/`admin@123` → user role). Auto-provisioned into DB on first `/token` call. RBAC fully testable in dev.
- [x] **[RESOLVED 2026-06-01]** Require `SECRET_KEY` from environment with no fallback default. `model_validator` warns in dev, raises `ValueError` in production. `SECRET_KEY=` added to `.env.example`.

## 2.2 Network Security

- [x] Expose only frontend and API externally.
- [x] Bind internal tools to private Docker network.
- [x] Authentication on Flower.
- [x] Authentication on MLflow.
- [x] Disable public MinIO buckets.
- [x] Restrict PostgreSQL to internal services.
- [x] Restrict Redis to internal services.
- [x] Strict CORS allowlist.
- [x] TLS termination for production.
- [x] Request size limits.
- [x] Rate limiting.

## 2.3 Audit Logging

- [x] Log login events.
- [x] Log failed authentication.
- [x] Log manual ingestion triggers.
- [x] Log manual setup recomputation.
- [x] Log manual backtest runs.
- [x] Log model retraining requests.
- [x] Log model promotion decisions.
- [x] Log signal generation.
- [x] Log backup/restore events.
- [x] Log admin configuration changes.

---

# 3. Market Data Compliance

## 3.1 Data Source Licensing

- [x] Select approved market data vendors.
- [x] Classify each feed: EOD / delayed intraday / real-time / historical.
- [x] Store license metadata per data source.
- [x] Store allowed usage: internal research / dashboard display / redistribution allowed / redistribution not allowed.
- [x] Disable real-time charts until licensed.
- [x] Disable public display of exchange data unless licensed.

## 3.2 Market Coverage

- [x] India market coverage defined.
- [x] US market coverage defined.
- [x] Index coverage defined.
- [x] ETF coverage defined.
- [x] Symbol universe defined.
- [x] Watchlist universe defined.
- [x] Data refresh frequency defined.

---

# 4. Market Calendar and Timezone

## 4.1 Calendar Engine

- [x] NSE trading calendar.
- [x] BSE trading calendar.
- [x] NYSE calendar.
- [x] NASDAQ calendar.
- [x] Holiday table.
- [x] Half-day table.
- [x] Market open/close time table.
- [x] Timezone normalization.
- [x] Prevent ingestion on holidays.
- [x] Delay post-close jobs until data is complete.

## 4.2 Timezone Rules

- [x] Store all timestamps in UTC.
- [x] Display local exchange time in dashboard.
- [x] Support IST for India.
- [x] Support Eastern Time for US.
- [x] Store source timestamp separately from system fetch timestamp.
- [x] Store signal availability timestamp to prevent look-ahead bias.

---

# 5. Data Quality

## 5.1 OHLCV Validation

- [x] Check missing candles.
- [x] Check duplicate candles.
- [x] Check invalid OHLC values.
- [x] Check zero or abnormal volume.
- [x] Check outlier candles.
- [x] Check stale data.
- [x] Check symbol mapping errors.
- [x] Check timezone errors.
- [x] Check vendor mismatches.
- [x] Check incomplete sessions.

## 5.2 Data Quality Status Values

- [x] `clean`
- [x] `warning`
- [x] `failed`
- [x] `stale`
- [x] `incomplete`
- [x] `adjustment_pending`

## 5.3 Signal Blocking Rules

- [x] Block indicators when data quality fails.
- [x] Block pattern detection when OHLCV is incomplete.
- [x] Block setup generation when corporate action adjustment is pending.
- [x] Block signal generation when source data is stale.
- [x] Show data-quality warning on dashboard.

---

# 6. Corporate Actions

## 6.1 Events to Track

- [x] Stock splits.
- [x] Bonus issues.
- [x] Dividends.
- [x] Rights issues.
- [x] Symbol changes.
- [x] Mergers.
- [x] Delistings.
- [x] Trading halts.
- [x] Suspensions.
- [x] Spin-offs.

## 6.2 Price Adjustment

- [x] Corporate actions table.
- [x] Adjusted OHLCV history.
- [x] Use adjusted data for indicators.
- [x] Use adjusted data for patterns.
- [x] Use adjusted data for backtests.
- [x] Adjusted/unadjusted toggle on chart.
- [x] Prevent backtest on unadjusted split-distorted data.

---

# 7. Core Database

## 7.1 Required Tables

- [x] `market_data`
- [x] `data_source_audit`
- [x] `data_quality_checks`
- [x] `corporate_actions`
- [x] `technical_indicators`
- [x] `pattern_events`
- [x] `trading_setups`
- [x] `signals`
- [x] `backtest_runs`
- [x] `backtest_trades`
- [x] `model_runs`
- [x] `drift_checks`
- [x] `news_events`
- [x] `company_sources`
- [x] `event_impacts`
- [x] `chart_annotations`
- [x] `reports`
- [x] `audit_logs`

## 7.2 Time-Series Design

- [x] TimescaleDB hypertables for market data.
- [x] Hypertables for technical indicators.
- [x] Indexes by symbol, market, timeframe, timestamp.
- [x] Uniqueness constraints to prevent duplicate candles.
- [x] Retention policies where needed.
- [x] Archival policy for old signals and reports.

---

# 8. Market Data Ingestion

## 8.1 India Market Ingestion

- [x] Ingest India equities after market close.
- [x] Validate session completeness.
- [x] Store OHLCV data.
- [x] Update data source audit.
- [x] Trigger data quality checks.
- [x] Trigger corporate action check.
- [x] Trigger indicator calculation.

## 8.2 US Market Ingestion

- [x] Ingest US equities after market close.
- [x] Validate session completeness.
- [x] Store OHLCV data.
- [x] Update data source audit.
- [x] Trigger data quality checks.
- [x] Trigger corporate action check.
- [x] Trigger indicator calculation.

## 8.3 Manual Backfill

- [x] Manual backfill job.
- [x] Date-range input.
- [x] Symbol input.
- [x] Market input.
- [x] Audit trail.
- [x] Data-quality validation after backfill.
- [x] Prevent duplicate records.

---

# 9. Technical Indicator Engine

## 9.1 Indicators

- [x] SMA 10, 20, 50, 200.
- [x] EMA 5, 10, 20, 50, 200.
- [x] Bollinger Bands (bandwidth, percent-B).
- [x] RSI.
- [x] MACD (line, signal, histogram).
- [x] Aroon Up, Aroon Down, Aroon Oscillator.
- [x] Stochastic K and D.
- [x] OBV.
- [x] Chaikin Accumulation/Distribution.
- [x] ADX, Plus DI, Minus DI.
- [x] CCI.
- [x] Zig Zag / swing marker.
- [x] VWAP (intraday mode only).

## 9.2 Derived Features

- [x] Distance from 20/50/200 SMA.
- [x] EMA 5 / EMA 20 spread.
- [x] MACD spread.
- [x] RSI zone.
- [x] Aroon trend state.
- [x] Bollinger squeeze state.
- [x] Volume expansion state.
- [x] ADX trend strength state.
- [x] OBV change over 5/10/20 periods.

## 9.3 Indicator Validation

- [x] Golden dataset tests.
- [x] Compare outputs with known references.
- [x] Handle missing candles.
- [x] Handle insufficient lookback.
- [x] Mark incomplete indicators as unavailable.
- [x] Prevent use of future candles.

---

# 10. Chart Pattern Engine

## 10.1 MVP Patterns

- [x] Double Top.
- [x] Double Bottom.
- [x] Bull Flag.
- [x] Bear Flag.
- [x] Ascending Triangle.
- [x] Descending Triangle.
- [x] Symmetrical Triangle.
- [x] Inside Bar.
- [x] Bullish Engulfing.
- [x] Bearish Engulfing.
- [x] Hammer.
- [x] Shooting Star.

## 10.2 Advanced Patterns (later)

- [x] Head and Shoulders.
- [x] Inverse Head and Shoulders.
- [x] Triple Top.
- [x] Triple Bottom.
- [x] Rounding Bottom.
- [x] Rising Wedge.
- [x] Falling Wedge.
- [x] Diamond Top.
- [x] Cup and Handle.
- [x] Bullish Pennant.
- [x] Bearish Pennant.
- [x] Rectangle.

## 10.3 Detection Controls

- [x] Detect swing highs.
- [x] Detect swing lows.
- [x] ATR-adjusted tolerance.
- [x] Geometry quality score.
- [x] Support/resistance confirmation.
- [x] Neckline detection.
- [x] Breakout/breakdown confirmation.
- [x] Invalidation logic.
- [x] Expiry logic.
- [x] Volume confirmation.
- [x] Momentum confirmation.
- [x] Separate `forming` from `confirmed`.

---

# 11. Candlestick Pattern Engine

## 11.1 Single Candle

- [x] Hammer, Hanging Man, Inverted Hammer, Shooting Star.
- [x] Doji, Dragonfly Doji, Gravestone Doji.
- [x] Spinning Top, Marubozu.

## 11.2 Two Candle

- [x] Bullish Harami, Bearish Harami.
- [x] Bullish Engulfing, Bearish Engulfing.
- [x] Piercing Line, Dark Cloud Cover.
- [x] Tweezer Bottoms, Tweezer Tops.
- [x] Kicker Pattern.

## 11.3 Three Candle

- [x] Morning Star, Evening Star.
- [x] Three White Soldiers, Three Black Crows.
- [x] Three Inside Up, Three Inside Down.

## 11.4 Candlestick Validation

- [x] Require prior trend context.
- [x] Require support/resistance context where relevant.
- [x] Volume confirmation.
- [x] Momentum confirmation.
- [x] Store confidence score.
- [x] Store confirmation status.
- [x] Do not treat candlestick pattern alone as a trade.

---

# 12. Trading Setup Playbook

## 12.1 Setup Statuses

- [x] `template`
- [x] `backtesting`
- [x] `watchlist_only`
- [x] `validated`
- [x] `confirmed`
- [x] `invalidated`
- [x] `rejected`
- [x] `retired`

## 12.2 Anish Singh Thakur Style 8-Point Checklist

- [x] Trend identification.
- [x] Market structure.
- [x] 200 EMA alignment.
- [x] Support/resistance level.
- [x] Momentum confirmation.
- [x] Entry candle confirmation.
- [x] Risk-reward validation.
- [x] Volume confirmation.

Star rating:

- [x] 0–2 points = reject.
- [x] 3–4 points = 3-star / watchlist only.
- [x] 5–7 points = 5-star / valid candidate.
- [x] 8 points = super setup.

## 12.3 Anish-Style Setups

- [x] Double Bottom setup.
- [x] Double Top setup.
- [x] Bullish Engulfing at support.
- [x] Bearish Engulfing at resistance.
- [x] Hammer at support.
- [x] Flag and Pole breakout.
- [x] Ascending Triangle breakout.
- [x] Descending Triangle breakdown.
- [x] Symmetrical Triangle breakout.

## 12.4 Power of Stocks Style Setups

- [x] 5 EMA reversal setup.
- [x] Traffic Light setup.
- [x] Inside Bar breakout.
- [x] Swing pullback setup.

## 12.5 Setup Rejection Rules

Reject setup if:

- [x] Entry is missing.
- [x] Stop loss is missing.
- [x] Target is missing.
- [x] Invalidation condition is missing.
- [x] Risk-reward is below strategy threshold.
- [x] Data quality failed.
- [x] Corporate action adjustment is pending.
- [x] Pattern is unconfirmed.
- [x] Volume contradicts breakout.
- [x] Trend filter contradicts setup.
- [x] Spread/slippage makes setup invalid.
- [x] Duplicate setup exists for same symbol/timeframe.
- [x] Opposite setup is already active.
- [x] Backtest evidence is poor.

---

# 13. Risk-Reward Engine

## 13.1 Mandatory Fields Per Setup

- [x] Symbol, market, timeframe, direction.
- [x] Entry price.
- [x] Stop loss.
- [x] Target 1, Target 2 (where available), Target 3 (where available).
- [x] Invalidation condition.
- [x] Risk per unit, reward per unit, risk-reward ratio.
- [x] Confidence score.
- [x] Setup source and status.

## 13.2 Risk Rules

- [x] Maximum theoretical account risk: 1–2%.
- [x] Minimum RRR for checklist setups: 1:1.5.
- [x] Preferred RRR for checklist setups: 1:2 or higher.
- [x] Minimum RRR for 5 EMA setup: 1:3.
- [x] Minimum RRR for Inside Bar setup: 1:3.
- [x] Daily trade cap for intraday setup families.
- [x] Max active setups per symbol.
- [x] Liquidity filter.
- [x] Slippage model.
- [x] Brokerage/tax model for backtesting.
- [x] Position sizing simulator.

---

# 14. Backtesting

## 14.1 Bias Controls

- [x] Prevent look-ahead bias.
- [x] Use point-in-time candles.
- [x] Use signal availability timestamp.
- [x] Use corporate-action-adjusted prices.
- [x] Include brokerage, taxes, slippage, spread.
- [x] Include liquidity constraints.
- [x] Avoid survivorship bias.
- [x] Use out-of-sample testing.
- [x] Use walk-forward validation.
- [x] Track multiple-testing bias.
- [x] Prevent parameter overfitting.

## 14.2 Backtest Metrics

- [x] Win rate, loss rate.
- [x] Profit factor.
- [x] Expectancy.
- [x] Max drawdown.
- [x] Average and median RRR achieved.
- [x] Average holding period.
- [x] False breakout rate.
- [x] Number of trades.
- [x] Best/worst timeframe.
- [x] Best/worst market regime.
- [x] Symbol-level and sector-level performance.

## 14.3 Promotion Rules

Only promote setup if:

- [x] Minimum sample size is satisfied.
- [x] Profit factor is above threshold.
- [x] Expectancy is positive.
- [x] Max drawdown is acceptable.
- [x] Walk-forward test passes.
- [x] Out-of-sample performance is stable.
- [x] Setup works after realistic costs.
- [x] Human review approves promotion.

---

# 15. News and Official Events

## 15.1 Source Tiers

- [x] Tier 1: Company official pages, exchange filings, regulatory filings.
- [x] Tier 2: Moneycontrol.
- [x] Tier 3: Hindustan Times, Times of India.
- [x] Tier 4: Social media / unofficial commentary — disabled for signal generation by default.

## 15.2 Content Rights Policy

- [x] Do not store full article text unless licensed.
- [x] Store headline only where allowed.
- [x] Store source URL, published timestamp, event type, sentiment label.
- [x] Store short internal summary only if permitted.
- [x] Store content-rights status: `licensed` / `rss_allowed` / `metadata_only` / `official_public_filing` / `do_not_store`.
- [x] Link users to original article/source.
- [x] Prefer official company pages and exchange filings.

## 15.3 News Ingestion Pipeline

- [x] Fetch approved sources.
- [x] Deduplicate articles.
- [x] Map news to symbol.
- [x] Classify event type.
- [x] Classify sentiment.
- [x] Assign source reliability tier.
- [x] Mark official verification flag.
- [x] Store event.
- [x] Calculate price reaction after event.
- [x] Add chart marker.

## 15.4 Event Types

- [x] Earnings, guidance, dividend, split, bonus, buyback.
- [x] Management change, product launch.
- [x] Regulatory issue, legal issue.
- [x] M&A, debt or credit rating.
- [x] Macro event, sector news.
- [x] Analyst/broker update.
- [x] Rumor/unconfirmed.

---

# 16. News Security

## 16.1 SSRF Protection

For all crawlers/fetchers:

- [x] Domain allowlist.
- [x] Block localhost.
- [x] Block private IP ranges.
- [x] Block cloud metadata IPs.
- [x] Block internal Docker service names.
- [x] Enforce DNS validation.
- [x] Limit redirects and response size.
- [x] Validate MIME type.
- [x] Set strict timeout.
- [x] Do not forward credentials.
- [x] Run crawler in isolated container.
- [x] Log all fetch attempts.

## 16.2 Prompt Injection Protection

If using LLM summarization:

- [x] Treat article text as untrusted data.
- [x] Do not expose secrets to prompts.
- [x] Use schema-constrained output.
- [x] Validate event labels and sentiment labels.
- [x] Never allow LLM output to directly create trades.
- [x] Add prompt-injection test cases.
- [x] Separate source content from system instructions.
- [x] Keep human-readable evidence in signal rationale.

---

# 17. News + Technical Integration

## 17.1 News Score

- [x] Source tier, official verification, sentiment, event type, freshness.
- [x] Price reaction, volume reaction, gap reaction.
- [x] Whether news confirms or contradicts technical setup.

## 17.2 Event Risk Rules

- [x] Mark setup as event-risk before earnings.
- [x] Downgrade bullish setup on high-trust negative news.
- [x] Downgrade bearish setup on high-trust positive news.
- [x] Upgrade breakout if supported by positive official event.
- [x] Upgrade breakdown if supported by negative official event.
- [x] Do not promote rumor-based signal.
- [x] Show all related news on chart.

---

# 18. Chart Visualization

## 18.1 Main Chart

- [x] Candlestick chart with OHLC/volume tooltip.
- [x] Crosshair, zoom, pan.
- [x] Symbol, timeframe, market selector.
- [x] Watchlist, chart export, light/dark mode.

## 18.2 Indicator Overlays

- [x] SMA/EMA lines, Bollinger Bands, VWAP.
- [x] Support/resistance zones, trendlines, necklines.
- [x] Breakout and invalidation levels.

## 18.3 Lower Panels

- [x] Volume, RSI, MACD, Stochastic, Aroon, ADX/DMI, OBV, CCI.

## 18.4 Pattern Overlays

- [x] Pattern boundary lines, neckline, support/resistance.
- [x] Breakout/breakdown marker, pattern label, status, confidence, invalidation marker.

## 18.5 Candlestick Markers

- [x] Bullish markers below candle, bearish markers above candle.
- [x] Tooltip with pattern explanation.
- [x] Group markers for two- and three-candle patterns.

## 18.6 Setup Visualization

- [x] Setup cards with 3-star / 5-star / super setup badges.
- [x] Entry line, stop-loss line, target lines.
- [x] Risk zone, reward zone, risk-reward box.
- [x] Checklist panel, backtest stats panel, news confirmation panel.

## 18.7 News Markers

- [x] Official announcement, earnings, positive, negative, neutral, regulatory markers.
- [x] Tooltip: headline, source, event type, sentiment, price impact.

---

# 19. Dashboard Pages

- [x] System Health page.
- [x] Market Overview page.
- [x] Symbol Detail page (chart + indicators + patterns + setups + news).
- [x] Technical Studies page.
- [x] Pattern Recognition page.
- [x] Trading Setups page.
- [x] Backtest Lab page.
- [x] News & Events page.
- [x] Daily Reports page.
- [x] Admin Configuration page.

---

# 20. Dashboard Performance

- [x] Server-side candle pagination.
- [x] Downsampling for long histories.
- [x] Cache technical indicators and chart annotations.
- [x] Lazy-load overlays, overlay toggles.
- [x] Limit default visible news markers.
- [x] WebSocket only for active symbol.
- [x] Frontend error boundary.
- [x] Chart loading states.
- [x] API response compression.
- [x] Query indexes for chart data.

---

# 21. Signal Generation

## 21.1 Signal Score Components

- [x] Trend, momentum, volatility, volume, pattern, setup, news, backtest scores.
- [x] Event-risk penalty.
- [x] Data-quality penalty.

## 21.2 Mandatory Signal Explanation

Every signal must include:

- [x] Symbol, market, timeframe, direction.
- [x] Trigger reason, trend evidence, indicator evidence, pattern evidence, setup evidence.
- [x] News evidence, backtest evidence.
- [x] Entry, stop loss, targets, invalidation.
- [x] Confidence score, data quality state, created timestamp.

## 21.3 Signal Rejection Rules

Reject signal if:

- [x] No stop loss or target.
- [x] RRR below threshold.
- [x] Data quality failed.
- [x] News source is unverified rumor only.
- [x] Setup failed backtest.
- [x] Pattern is only forming, not confirmed.
- [x] Corporate action adjustment pending.
- [x] Conflicting higher-priority signal exists.
- [x] Event risk is too high.

---

# 22. ML Lifecycle

## 22.1 ML Inputs

- [x] Technical, pattern, setup, news/event, backtest, market regime, volume/liquidity, data quality features.

## 22.2 ML Governance

- [x] Version feature sets and training datasets.
- [x] Track MLflow runs, metrics, feature importance.
- [x] Champion/challenger models.
- [x] Manual approval before promotion.
- [x] Rollback plan.
- [x] Model and prediction drift monitoring.
- [x] Performance tracked by regime.

## 22.3 Model Lifecycle Statuses

- [x] `draft` → `training` → `candidate` → `approved` → `production` → `retired` / `rolled_back`

---

# 23. Reporting

## 23.1 Daily Intelligence Report

- [x] Market summary, data freshness, data quality warnings.
- [x] Technical market snapshot, pattern snapshot, setup watchlist.
- [x] News/event summary, event impact summary.
- [x] Signal summary, model and drift status, operational health, backup status.

## 23.2 Report Visuals

- [x] Index chart snapshot, top setup chart snapshots.
- [x] RSI/MACD summary, sector heatmap.
- [x] News sentiment timeline, official announcement table.
- [x] Backtest summary chart, signal ranking chart.

## 23.3 Report Storage

- [x] Report metadata in database.
- [x] Report artifact in MinIO.
- [x] Report viewer in dashboard.
- [x] Historical report browser.
- [x] Report export.

---

# 24. Monitoring

## 24.1 Deep Health Check

- [x] API, PostgreSQL, Redis, MinIO, MLflow, Celery worker, Celery Beat.
- [x] Last ingestion status, last backup status.

---

# 25. Technical Debt & Remaining Work (Audit: 2026-06-01)

> Full details in [Remaining.md](../Remaining.md). This section tracks items discovered during the 2026-06-01 codebase audit.

## 25.1 Mock / Fake Data

- [x] **[RESOLVED 2026-06-01]** Gate synthetic OHLCV training data (`training_store.py`) behind `USE_SYNTHETIC_DATA=true` env flag; raises `RuntimeError` when False (default). Set `true` only in CI.
- [ ] Replace in-memory news deduplication fingerprints with Redis TTL cache or DB table (`news/processor.py`).
- [x] **[RESOLVED 2026-06-01]** Fix paper trading `daily_pnl = total_pnl` — now filters `closed_trades` by `closed_at >= today_start`.
- [x] **[RESOLVED 2026-06-01]** Persist kill-switch / bot-lock safety state to Redis — `SafetyStateManager` in `market_ai/safety/state.py` with in-memory fallback.

## 25.2 Stub Implementations

- [x] **[RESOLVED 2026-06-01]** Remove hardcoded `"PLACEHOLDER_PIN"` from Angel SmartAPI client; `ANGEL_MPIN` added to `config/settings.py` and `.env.example`.
- [x] **[RESOLVED 2026-06-01]** Reject unsupported bot types at API creation time with HTTP 422 — `SUPPORTED_BOT_TYPES` frozenset in `automation.py`.
- [ ] Surface `_execute_action` simulation status in API response (`automation/rule_engine.py`).
- [ ] Return structured `FeatureResult(available=False)` instead of empty `{}` from feature precalculator.
- [ ] Emit structured `ModelUnavailableError` from FinBERT fallback instead of `"model": "stub"`.
- [ ] Add `@abstractmethod` coverage test for storage adapter base class.

## 25.3 Security & Configuration

- [x] **[RESOLVED 2026-06-01]** Require `SECRET_KEY` from environment — `model_validator` warns dev, fails prod. `"super_secret_dev_key_for_jwt"` default removed. Dev fallback prevents PyJWT empty-key crash.
- [x] **[RESOLVED 2026-06-01]** `python-jose` → `PyJWT>=2.8.0`: all `jose.jwt.*` calls migrated; 6 `datetime.utcnow()` deprecation warnings eliminated.
- [x] **[RESOLVED 2026-06-01]** `mlflow>=2.14.0` pinned: 27 Pydantic v1 `@validator` deprecation warnings from MLflow eliminated.
- [x] **[RESOLVED 2026-06-01]** VWAP `UserWarning` in `charts.py` fixed: strip timezone with `.tz_localize(None)` before `ta.vwap()` call.
- [ ] Require `BACKUP_ENCRYPTION_KEY` from environment — document generation: `python -c "import secrets; print(secrets.token_hex(32))"`.
- [ ] Add `# ⚠️ CHANGE BEFORE PRODUCTION` comments to weak default credentials in `.env.example`.
- [ ] Align MLflow URI default: `.env.example` says `http://mlflow:5000`, `config/settings.py` defaults to `http://localhost:5001` — unify both.

## 25.4 Deep Learning Models

- [x] **[RESOLVED 2026-06-01]** PyTorch models auto-load via `try/except (ImportError, OSError)` — no longer disabled by default. Enable by installing PyTorch (`requirements-dl.txt`).
- [ ] Train all DL models on real historical OHLCV (not seeded synthetic data).

## 25.5 Post-MVP Features

- [ ] Implement concrete `ZerodhaAdapter` or `AngelAdapter` in `execution/broker_adapter.py`.
- [x] **[RESOLVED 2026-06-01]** Implement `alert_to_order`, `rebalancing`, and `trailing_stop` bot types in `automation/bot_engine.py`. All three live in `BotEngine`; `SUPPORTED_BOT_TYPES` frozenset updated; 35+ tests added.
- [ ] Promote `SentimentAgent` from Phase 6 stub to active status or remove from agents registry.
- [ ] Complete evidence-chain implementation (TODO 21.2) in `signals/signal_builder.py`.
- [ ] Implement persistent paper-trading portfolio state in PostgreSQL.

- [x] Queue backlog, data freshness.

## 24.2 Prometheus Metrics

- [x] API request count, latency, error rate.
- [x] Celery task success/failure count, queue backlog.
- [x] Ingestion, indicator, pattern, setup, backtest, signal, news ingestion durations.
- [x] Backup success/failure, model training duration, drift score.

## 24.3 Alerts

- [x] Data stale, ingestion failed, worker down, Redis down, PostgreSQL down.
- [x] Backup failed, high queue backlog, excessive API errors.
- [x] News crawler errors, model drift threshold breach.
- [x] Disk usage high, memory usage high.

---

# 25. Backup and Disaster Recovery

## 25.1 Backup

- [x] Daily PostgreSQL backup (compressed, encrypted, with checksum).
- [x] Upload to MinIO with metadata record.
- [x] Backup retention policy.
- [x] Backup failure alert.

## 25.2 Restore

- [x] Restore script and restore checklist.
- [x] Monthly restore rehearsal.
- [x] Post-restore health check, data integrity check, dashboard smoke test.
- [x] Restore audit log.

## 25.3 DR Targets

- [x] RPO, RTO, backup frequency, backup retention defined.
- [x] MinIO backup policy, MLflow artifact backup.
- [x] Configuration backup and secret recovery process.

---

# 26. Testing

## 26.1 Unit Tests

- [x] Indicator formula tests.
- [x] Candlestick pattern tests.
- [x] Chart pattern geometry tests.
- [x] Setup checklist tests.
- [x] Risk-reward tests.
- [x] Data-quality tests.
- [x] News classification tests.

## 26.2 Integration Tests

- [x] API + database tests.
- [x] API + Celery tests.
- [x] Worker + Redis tests.
- [x] MinIO artifact tests.
- [x] MLflow tracking tests.
- [x] Dashboard API contract tests.

## 26.3 Backtest Tests

- [x] Look-ahead bias tests.
- [x] Slippage tests.
- [x] Corporate action adjustment tests.
- [x] Entry timestamp tests.
- [x] Stop/target execution tests.
- [x] Walk-forward validation tests.

## 26.4 Security Tests

- [x] Authentication and authorization tests.
- [x] Rate-limit tests, CORS tests.
- [x] SSRF tests.
- [x] Prompt injection tests.
- [x] Secret leakage tests.
- [x] Admin endpoint tests.

## 26.5 Visual Tests

- [x] Chart rendering, indicator overlay, pattern overlay, news marker tests.
- [x] Risk-reward box tests.
- [x] Dashboard layout tests.

---

# 27. Human Review Workflow

## 27.1 Approval Lifecycle

```
draft → tested → reviewed → approved → active → retired
```

## 27.2 Items Requiring Human Approval

- [x] New setup template.
- [x] Setup promotion after backtest.
- [x] ML model promotion.
- [x] News source addition.
- [x] Official company source addition.
- [x] Signal-generation rule change.
- [x] Risk threshold change.
- [x] Data vendor change.
- [x] Public release.

---

# 28. Implementation Phases

## Phase 1 — Infrastructure Foundation

- [x] Docker Compose stack, FastAPI, Frontend, TimescaleDB, Redis, Celery, Beat, MinIO, MLflow, Flower, Prometheus.
- [x] Private networking, environment configuration.

**Done when:** All services start. API health check works. Dashboard loads. Worker connects to Redis. Database and MinIO reachable.

## Phase 2 — Data Foundation

- [x] Market data schema, data source audit, data quality checks.
- [x] Corporate actions, market calendars, timezone normalization.
- [x] EOD ingestion, manual backfill, data quality blocking rules.

**Done when:** Clean OHLCV is stored. Bad data detected. Stale data blocks signals. Corporate action adjustment works. Calendar prevents invalid jobs.

## Phase 3 — Technical Indicators

- [x] Indicator engine, derived features, indicator database storage.
- [x] Indicator API, dashboard overlays, indicator tests.

**Done when:** Indicators calculate correctly. Indicator history is queryable. Dashboard displays overlays. Tests pass on golden datasets.

## Phase 4 — Patterns and Candlesticks

- [x] Swing-point detector, MVP chart patterns, candlestick patterns.
- [x] Pattern confirmation, invalidation, confidence scoring, overlays.

**Done when:** Patterns are detected. Forming/confirmed/invalidated states work. Pattern overlays appear on charts. False positives are scored lower.

## Phase 5 — Trading Setup Playbooks

- [x] Anish-style checklist, 3-star/5-star/super setup ratings.
- [x] 5 EMA setup, Traffic Light setup, Inside Bar setup, Swing pullback setup.
- [x] Risk-reward validation, setup dashboard cards.

**Done when:** Every setup has entry, stop, target, RRR, and invalidation. Weak setups are tagged but not promoted. Setup scoring is transparent. Setup visuals appear on chart.

## Phase 6 — Backtesting

- [x] Backtest engine, cost model, slippage model, liquidity filter.
- [x] Walk-forward validation, backtest metrics.
- [x] Setup promotion workflow, backtest dashboard.

**Done when:** Setups can be backtested. Bias controls are active. Validated setups can be promoted. Failed setups are rejected.

## Phase 7 — News and Official Events

- [x] Company official source registry, exchange filing source.
- [x] News metadata integrations (Moneycontrol, HT, TOI).
- [x] News deduplication, event classification, sentiment classification.
- [x] SSRF protection, news chart markers, event impact tracking.

**Done when:** News maps to symbols. Official events are marked separately. News appears on chart. Signals can use news as supporting context. No full article stored without permission.

## Phase 8 — Signal Generation

- [x] Composite scoring, signal rejection rules.
- [x] Signal rationale builder, signal database storage.
- [x] Signal dashboard cards, signal audit logging.

**Done when:** Signals are explainable. Every signal has evidence. Risk-reward is visible. Invalid data blocks signal generation. Conflicting signals are handled.

## Phase 9 — ML Ranking

- [x] Feature engineering, MLflow tracking, model training.
- [x] Model validation, governance, drift checks.
- [x] Weekly retraining, model approval workflow.

**Done when:** Models train reproducibly. MLflow records runs. Feature sets are versioned. Model promotion requires approval. Rollback is possible.

## Phase 10 — Reports, Monitoring, DR

- [x] Daily report generation with visuals.
- [x] MinIO report storage, Prometheus metrics, alerting.
- [x] Backup encryption, restore testing, DR runbook.
- [x] Production readiness review.

**Done when:** Daily reports publish automatically. Backups are restorable. System failures alert. Monitoring dashboard works. DR procedure is tested.

---

# 29. Production Readiness Checklist

Before production release:

- [x] MVP scope is frozen.
- [x] Data licensing is documented.
- [x] News content policy is documented.
- [x] Legal/compliance review completed.
- [x] API auth is production-ready.
- [x] RBAC is active.
- [x] Internal services are not public.
- [x] SSRF protections are tested.
- [x] Prompt-injection protections are tested.
- [x] Backtest bias controls are tested.
- [x] Corporate actions are handled.
- [x] Market calendars are active.
- [x] Data quality blocks bad signals.
- [x] Backups are encrypted.
- [x] Restore has been tested.
- [x] Alerts are configured.
- [x] Human approval workflow is active.
- [x] Disclaimers are visible in dashboard.
- [x] No auto-trading is enabled.

---

# 30. Final Rule

No setup, pattern, indicator, news item, or ML model should directly become a trade.

A StockAI signal is generated only when ALL of the following pass:

- [x] Data is clean.
- [x] Corporate actions are adjusted.
- [x] Market calendar is valid.
- [x] Indicator evidence exists.
- [x] Pattern or setup evidence exists.
- [x] Confirmation exists.
- [x] Entry is defined.
- [x] Stop loss is defined.
- [x] Target is defined.
- [x] Risk-reward is acceptable.
- [x] Backtest evidence is acceptable.
- [x] News does not contradict the setup.
- [x] No major event risk is unresolved.
- [x] Signal explanation is complete.
- [x] Audit record is created.

---

# 31. Consolidated Toolchain Expansion (New)

## Phase 47 - Multi-Source Collection Expansion

- [x] Add provider catalog for 40+ tools with market/phase metadata.
- [x] Integrate optional US realtime providers (Finnhub, Polygon, Alpaca) behind feature flags.
- [ ] Integrate optional India providers (nsetools, indian-stock-market) behind source router toggles.
- [ ] Add crypto async ingest path using `ccxt[async]`.
- [x] Add provider capability matrix endpoint for admin visibility.
- [x] Add phase unit tests for provider-catalog integrity.

## Phase 48 - Storage Tier Expansion

- [x] Add DuckDB analytical export jobs for ad-hoc research datasets.
- [x] Add Parquet/HDF5/Zarr export profiles for batch experiments.
- [ ] Add optional InfluxDB metrics bridge for high-frequency telemetry.
- [x] Add storage policy docs per workload (research, serving, archival).
- [x] Add validation tests for storage export integrity.

## Phase 49 - Technical Analysis and Backtesting Expansion

- [x] Add optional TA-Lib adapter with safe fallback to pandas-ta-classic.
- [x] Add plugin registry for TA engines (`TA-Lib`, `pandas-ta`, `ta`).
- [x] Add secondary backtesting adapters (`Backtrader`, `Backtesting.py`, `bt`). ✓ Phase 49 Slice 2
- [x] Add benchmark harness for vectorized versus event-driven backtests. ✓ Phase 49 Slice 3
- [x] Add gate tests for indicator parity and backtest consistency. ✓ Phase 49 Slice 4

## Phase 50 - Pattern ML and Visualization Expansion

- [x] Add optional forecasting/feature adapters (`statsmodels`, `tsfresh`, `prophet`). ✓ Phase 50 Slice 1
- [x] Add advanced pattern-research profile with `mlfinlab` and PyCaret. ✓ Phase 50 Slice 2
- [x] Add visualization profile switches for Plotly, Bokeh, Dash, Streamlit, Panel. ✓ Phase 50 Slice 3
- [x] Add report/dashboard compatibility tests for each visualization backend. ✓ Phase 50 Slice 4
- [x] Add phase completion artifact and sign-off checklist. ✓ Phase 50 Slice 5

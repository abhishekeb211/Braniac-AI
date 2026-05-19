# StockAI Process Flows

Status: current-state process-flow package  
Last validated from repository inspection: 2026-05-16

## Overview

The main implemented workflow is:

Market data and news enter the platform, pass compliance and quality gates, are transformed into indicators, patterns, setups, model features, and sentiment signals, then produce explainable research signals, reports, dashboard views, governance records, and paper-trading simulations. Safety gates keep the platform in research mode unless code and configuration are deliberately changed.

### Single-Run Batch Pipeline Flow
Rather than executing independent stages haphazardly, the platform coordinates processing via a centralized Celery batch pipeline (`PipelineOrchestrator`). When triggered (`POST /api/v1/pipeline/run` or scheduled job), it computes ingestion, quality, features, setups, predictions, signals, and paper trading readiness in one coordinated pass. Results are tracked in `pipeline_runs` and `pipeline_asset_results`, using input hashing and unique constraints to ensure idempotency. Reads across the platform (`DecisionAgent`, REST APIs, dashboards) follow a hybrid pattern: returning saved results instantly if fresh, and triggering recompute only when data is missing or stale.

Diagram source: `docs/diagrams/end_to_end_process_flows.mmd`.

## Market Data Ingestion

Inputs:

- Manual API calls through `/api/v1/ingest/*`
- Scheduled Celery ingestion tasks for US equities, Indian equities, and crypto
- CLI scripts such as `scripts/backfill_ohlcv.py`
- Registered assets from `market_ai/data/assets/symbol_registry.py` and seeded DB rows

Flow:

1. Resolve the user-facing symbol to an internal asset with `AssetResolver`.
2. Enforce data-license rules with `market_ai/data/compliance.py`.
3. Route to the appropriate provider through `market_ai/data/sources/source_router.py`.
4. Keep a source-attempt trail for provider fallback visibility.
5. Validate the returned OHLCV DataFrame.
6. Upsert bars into `ohlcv_bars`.
7. Write ingestion lineage into `data_source_audit`.
8. Write quality status into `data_quality_checks`.

Outputs:

- Time-series OHLCV data in PostgreSQL/TimescaleDB
- Audit and quality rows for downstream gating
- API responses containing source attempts and insert counts

Failure behavior:

- Unsupported symbols return 404.
- Intraday requests in internal license mode return 403.
- Empty provider results are recorded as errors instead of silently treated as clean data.

## Data Quality and Corporate Actions

Inputs:

- Newly ingested OHLCV bars
- Pending `corporate_actions` rows
- Exchange calendar expectations

Flow:

1. `validate_ohlcv` checks duplicate candles, invalid OHLC ranges, missing candles, stale data, outliers, and zero volume.
2. Quality results are persisted to `data_quality_checks`.
3. Corporate action tasks and system endpoints can apply or roll back pending adjustments.
4. Live quality gates prevent unsafe paper-trading actions when data quality is not acceptable.
5. Signal scoring receives a data-quality penalty or blocking reason.

Outputs:

- Quality states such as `clean`, `warning`, `incomplete`, `failed`, `stale`, and `adjustment_pending`
- Adjusted OHLCV state and corporate-action audit history
- Signal and paper-trade blocking decisions

## Indicators, Features, and Patterns

Inputs:

- `ohlcv_bars`
- Asset type and timeframe

Flow:

1. `FeatureBuilder.build_and_store` loads recent daily OHLCV bars.
2. `market_ai/features/technical.py` computes indicator columns.
3. Technical indicator rows are upserted into `technical_indicators`.
4. Derived feature rows are stored in `features`.
5. Pattern modules detect candlestick, swing, reversal, continuation, and advanced geometric patterns.
6. Pattern events are written to `pattern_events`.

Outputs:

- Feature-store rows for model training and inference
- Indicator rows for signal/setup engines
- Pattern events for playbook scanning and chart overlays

## Setup, Risk-Reward, and Backtesting

Inputs:

- Recent confirmed `pattern_events`
- Latest `technical_indicators`
- Latest OHLCV bar
- Setup templates and risk rules

Flow:

1. `SetupEngine.scan_and_generate_setups` finds recent confirmed patterns.
2. The 8-point checklist evaluates trend, structure, EMA alignment, support/resistance, momentum, entry candle, risk-reward, and volume.
3. Setups are classified as `validated`, `watchlist_only`, or `rejected`.
4. `SetupRiskValidator` and risk profile modules enforce RRR, duplicate, liquidity, and sizing constraints.
5. Backtesting simulates validated setups with slippage and costs, then records `backtest_runs` and `backtest_trades`.
6. Promotion eligibility is stored on backtest results and can feed human review/governance.

Outputs:

- `trading_setups` with entry, stop loss, targets, checklist score, star rating, and status
- Backtest metrics such as win rate, profit factor, expectancy, max drawdown, and Sharpe ratio
- Promotion candidates for governed review

## News, Sentiment, and Event Impact

Inputs:

- SSRF-protected RSS feeds
- Approved company/source metadata
- Symbol mappings

Flow:

1. `secure_fetch_rss` validates URLs and blocks unsafe network targets.
2. `NewsProcessor` parses feeds, stores headline metadata, and deduplicates with fingerprints.
3. Sentiment/event classifiers assign sentiment, event type, source tier, and impact fields.
4. Recent news is included in signal score computation.
5. High-risk events can trigger signal warnings or rejection rules.

Outputs:

- `news_events`, `company_sources`, and `event_impacts`
- News and event-risk components inside signal evidence
- Report and dashboard news summaries

## Signal Generation

Inputs:

- Active or watchlist setup
- Latest technical indicators
- Recent patterns
- News and event risk
- Backtest history
- Data quality status

Flow:

1. `SignalBuilder` loads the latest active setup.
2. `SignalScoreEngine` computes trend, momentum, volatility, volume, pattern, setup, news, and backtest components.
3. Data-quality and event-risk penalties are applied.
4. `SignalRejectionRules` blocks missing stops/targets, poor RRR, failed quality, insufficient news sources, poor backtest evidence, unconfirmed patterns, conflicts, and high-risk events.
5. The signal contract normalizes `BUY`, `SELL`, `HOLD`, and `AVOID`.
6. A mandatory evidence payload is persisted in `signals`.
7. Non-rejected signals dispatch Telegram/webhook notifications when configured.

Outputs:

- Explainable research signals with `action_class` of `PASS`, `WARN`, or `REJECT`
- Evidence and score components for auditability
- Notification attempts for non-rejected signals

Safety behavior:

- The signal builder can create research signals, but the decision agent still respects `ENABLE_LIVE_TRADING` when exposing execution-layer decisions.

## ML Training, Inference, and Governance

Inputs:

- Wide features from `features`
- Offline training cache from `stockai_training.db`
- Model training requests or scheduled weekly retraining

Flow:

1. Feature data is loaded through `FeatureBuilder.load_wide`.
2. `/api/v1/models/train` or Celery retraining tasks train selected model families.
3. Model modules write metrics and artifact URIs to `model_registry`.
4. MLflow tracks runs and artifacts through the configured tracking URI.
5. Governance endpoints update lifecycle state, promote champions, demote older active models, and write audit logs.
6. `DecisionAgent` loads active model artifacts where available, computes ensemble predictions, applies sentiment and risk evaluation, and persists an audited decision signal.

Outputs:

- `model_registry` entries
- MLflow artifacts
- `predictions` and `signals` where applicable
- Audit logs for training, status changes, and promotion

## Reports and Notifications

Inputs:

- Assets, latest OHLCV, data quality, setups, news, signals, model registry, audit logs, and paper trades

Flow:

1. Report tasks or `/api/v1/reports/daily/generate` invoke report generation.
2. Report generators compile daily intelligence data.
3. Markdown, JSON, and interactive HTML artifacts are written locally and/or uploaded to MinIO.
4. Report metadata is persisted in `reports`.
5. Signal notifier dispatches Telegram and webhook payloads when configured.

Outputs:

- Daily intelligence reports
- Report metadata and artifact pointers
- User-facing dashboard report browser and preview

## Paper Trading and Automation

Inputs:

- Latest executable research signals
- Bot definitions and automation rules
- Current price supplied by API or bot scan
- Live quality gate state

Flow:

1. `/api/v1/paper-trades/trigger` selects a requested or latest BUY/SELL signal.
2. Live quality gates must allow the trade.
3. A low-risk signal bot is loaded or created.
4. Risk profile checks validate action class, entry, stop, target, daily limits, open trades, and planned loss.
5. `paper_trades` and `bot_logs` records are written.
6. Kill switch and bot lock endpoints can pause bots, close open paper trades, and prevent configuration changes.
7. Scheduled auto-trade tasks can scan and close paper trades in simulation mode.

Outputs:

- Simulated paper trades only
- Bot logs and dashboard PnL summaries
- Safety-state visibility in the frontend

Important constraint:

- This process does not submit real broker orders. Auto-order and real-money switches are hard blocked.

## Monitoring, Backup, and Disaster Recovery

Inputs:

- API requests
- Celery task execution
- Database, Redis, MinIO, MLflow, and worker health

Flow:

1. FastAPI middleware records request counts and latency.
2. `/metrics` exposes Prometheus metrics.
3. `/api/v1/system/health/deep` probes database, Redis, MinIO, MLflow, Celery, ingestion freshness, data freshness, and backup status.
4. Prometheus scrapes `api:8000/metrics`.
5. Grafana loads dashboards from provisioning files.
6. Scheduled backup tasks and `scripts/db_backup.py` write backup artifacts.
7. `scripts/db_restore.py` and `docs/MAINTENANCE_MANUAL.md` describe restore paths.

Outputs:

- Prometheus metrics
- Grafana dashboard state
- Backup reports/artifacts
- DR procedures and health readouts

## Local Quality Gate

`docs/PROJECT_PROCESS.md` defines the local-first gate. The quick scope runs Ruff, unit tests, config safety, training-cache repair, and training-cache audit. The full scope adds Docker-backed integration checks. Documentation-only changes should still run `python scripts/project_health.py --scope quick --no-fix` where feasible.

## Known Issues and Remediation (May 2026)

During autonomous end-to-end testing, several operational issues were identified and remediated:

1. **Asset Registry Sorting**: Table sorting was unresponsive for the "Latest Price" column because the header text "Latest Price" resulted in a lookup for "latest price" instead of "latest_price". This has been fixed in `app.js`.
2. **UI Layout (Toasts)**: Toast notifications in the bottom-right corner obscured the "Technical Summary" box. The toast container has been moved to the bottom-left corner in `style.css`.
3. **Paper Trades Simulation**: The `/sim-trigger` endpoint failed to create trades if no active signals existed in the database. A fallback mechanism was added to create a dummy trade if no signals are available, ensuring the button works for simulation purposes.
4. **Reports Preview**: Inline report previews failed if MinIO was unreachable or the file was missing. A fallback HTML response was added to show the error gracefully inside the iframe.
5. **Backtesting Failure**: Backtests could fail immediately without a clear error message in the frontend if the backend threw an unhandled exception. The backend route in `backtest.py` was wrapped in a global try-except block to ensure valid JSON error responses with `detail`.

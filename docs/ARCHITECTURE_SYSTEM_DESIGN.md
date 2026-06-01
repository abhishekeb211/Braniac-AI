# StockAI Architecture and System Design

Status: current-state architecture package  
Last validated from repository inspection: 2026-05-20
Primary source of truth: code, configuration, database models, migrations, tests, and then documentation
Owner: platform engineering
Audience: engineering, architecture, and operations teams
Document class: active

## System Boundary

StockAI is an internal market research platform for India equities, US equities, indices, and crypto. It ingests market and news data, validates data quality, computes indicators and patterns, evaluates setup playbooks, runs backtests and model ranking, generates explainable research signals, supports paper-trading simulations, and exposes dashboards, reports, audit trails, and operational health checks.

The current system is not a live brokerage execution platform. `ENABLE_REAL_MONEY_TRADING` and `ENABLE_AUTO_ORDER` are hard-blocked in `config/settings.py`. `ENABLE_LIVE_TRADING` defaults to false, which means decision-agent output is held at research mode unless deliberately changed. Paper trading is enabled and constrained by low-risk controls.

## Runtime Architecture

The deployed local runtime is defined by `docker-compose.yml` and split across public and private bridge networks.

| Service | Role | Network exposure | Source |
|---|---|---|---|
| `api` | FastAPI app, REST API, Prometheus metrics, auth, orchestration endpoints | Public and private, host port `8000` | `services/api/main.py`, `Dockerfile` |
| `frontend` | Nginx-served vanilla JS/CSS dashboard | Public, host port `3005` | `services/frontend/index.html`, `services/frontend/app.js` |
| `postgres` | PostgreSQL plus TimescaleDB for relational and time-series data | Private only | `market_ai/db/models.py`, `alembic/versions` |
| `redis` | Celery broker/result backend and background task status storage | Private only | `services/worker/celery_app.py` |
| `minio` | S3-compatible artifact store for reports, backups, and MLflow artifacts | Private, console bound to localhost `9001` | `scripts/db_backup.py`, report generators |
| `mlflow` | Model tracking and artifact registry | Private only | model training modules and `docker-compose.yml` |
| `celery-worker` | General asynchronous task execution | Private only | `services/worker/tasks/*` |
| `celery-beat` | Scheduled job dispatcher | Private only | `services/worker/celery_app.py` |
| `india-data-worker` | One-shot India ingestion worker container | Private only | `services/worker/tasks/ingest_indian_equities.py` |
| `crypto-data-worker` | One-shot crypto ingestion worker container | Private only | `services/worker/tasks/ingest_crypto.py` |
| `flower` | Celery worker monitoring | Public and private, host port `5555` | `docker-compose.yml` |
| `prometheus` | Scrapes API metrics at `/metrics` | Private network, host port `9090` | `monitoring/prometheus.yml` |
| `grafana` | Provisioned dashboard viewer | Public and private, host port `3002` | `monitoring/grafana/provisioning` |

Diagram source: `docs/diagrams/container_architecture.mmd`.

## API Surface

FastAPI is assembled in `services/api/main.py`. It adds CORS, gzip, request logging, global exception handling, `/health`, and mounted Prometheus `/metrics`. Production-like environments attach `get_current_user` dependencies to protected routers.

| Prefix | Responsibility |
|---|---|
| `/api/v1/auth` | Token login and current-user identity |
| `/api/v1/assets` | Asset registration, lookup, index constituent views, asset details, OHLCV helpers |
| `/api/v1/ingest` | On-demand ingestion, market-specific ingestion triggers, OHLCV reads, auto-sync job status |
| `/api/v1/features` | Feature build and feature history access |
| `/api/v1/models` | Synchronous model training, registry listing, lifecycle status, promotion, governance history |
| `/api/v1/predictions` | Prediction history and latest prediction lookup |
| `/api/v1/reasoning` | Decision agent and market-state analysis endpoints |
| `/api/v1/audit` | Data-source and signal audit reads |
| `/api/v1/system` | Deep health, system info, corporate-action apply/rollback |
| `/api/v1/backtest` | Walk-forward/setup backtest execution |
| `/api/v1/portfolio` | Portfolio summary |
| `/api/v1/signals` | Signal listing, latest signal, and signal generation |
| `/api/v1/reports` | Daily report generation, report listing, content, and export |
| `/api/v1/governance` | Human approval request lifecycle |
| `/api/v1/setups` | Setup listing and promotion workflow |
| `/api/v1/automation` | Automation rules, bots, bot logs, kill switch, and WebSocket telemetry |
| `/api/v1/alerts` | Alert creation, history, execution, and deletion |
| `/api/v1/paper-trades` | Paper trade history, dashboard, kill switch, bot lock, signal-backed trigger, auto-bot controls |
| `/api/v1/sentiment` | Symbol sentiment and market overview |

## Core Modules

| Layer | Current modules | Main responsibilities |
|---|---|---|
| Configuration and safety | `config/settings.py` | Environment schema, database/Redis/MinIO/MLflow URLs, data-license mode, hard safety blocks |
| Assets and calendars | `market_ai/data/assets/*` | Symbol registry, resolver, exchange calendars, UTC normalization |
| Data sources | `market_ai/data/sources/*` | yfinance, Stooq, Alpha Vantage, Angel, Zerodha, CCXT, CoinGecko, source fallback trail |
| Data actions | `market_ai/data/actions/*` | EOD ingestion helpers, backfill, corporate actions, adjustment engine |
| Data quality | `market_ai/data/quality/*`, `market_ai/data/blocking_guard.py` | OHLCV validation, live quality gate, signal-blocking decisions |
| Features and patterns | `market_ai/features/*` | Technical indicators, derived features, swing points, candlestick and chart-pattern detection |
| Setups and risk | `market_ai/strategies/*`, `market_ai/risk/*`, `market_ai/playbooks/*` | 8-point checklist, setup validation, RRR, sizing, news integration |
| Backtesting | `market_ai/backtesting/*` | Cost model, setup backtesting, walk-forward validation |
| News and sentiment | `market_ai/news/*`, `market_ai/sentiment/*`, `market_ai/security/ssrf.py` | SSRF-protected feed fetch, deduplication, FinBERT/rule fallback sentiment, event classification |
| Signals | `market_ai/signals/*` | Weighted scoring, rejection rules, signal contract normalization, explainable evidence builder |
| Agents | `market_ai/agents/*` | Decision agent, market context agent, LangGraph-style orchestration stubs |
| Models | `market_ai/models/*` | LGBM, CatBoost, XGBoost, random forest, ANN, CNN/LSTM variants, transformers, stacking |
| Forecasting and feature extraction | `market_ai/forecasting/adapters/*` | Fail-closed adapter registries for `statsmodels`, `prophet`, and `tsfresh`; opt-in forecasting and automated feature extraction |
| ML research profile | `market_ai/research/adapters/*` | Fail-closed experiment adapters for `mlfinlab` and `pycaret`; optional research acceleration without altering default model pipelines |
| Automation | `market_ai/automation/*` | Rules, DCA/grid/signal bot engine, safety-checked simulated execution |
| Reporting and notifications | `market_ai/reporting/*`, `market_ai/reports/*`, `market_ai/notifications/*` | Daily reports, HTML/JSON/Markdown artifacts, Telegram/webhook dispatch |
| Monitoring | `market_ai/monitoring/*`, `services/api/main.py` | Drift checks, Prometheus counters/histograms, deep health checks |
| TA engine plugin registry | `market_ai/ta/*` | Priority-ordered adapter registry for TA-Lib, pandas_ta, pandas_ta_classic; fail-closed optional engine selection; default pipeline uses pandas_ta_classic directly |
| Optional storage adapters | `market_ai/storage/adapters/*` | Fail-closed DuckDB and Parquet backends for offline analytical snapshots and batch exports; availability gated via importlib.util.find_spec |
| Visualization backend adapters | `market_ai/visualization/adapters/*` | Fail-closed chart/backend registry for Plotly, Bokeh, Dash, Streamlit, and Panel; default frontend remains unchanged |

Diagram source: `docs/diagrams/module_map.mmd`.

## Data and Storage Design

The canonical online store is PostgreSQL plus TimescaleDB. The ORM model list in `market_ai/db/models.py` currently defines these tables:

`users`, `assets`, `ohlcv_bars`, `data_source_audit`, `features`, `predictions`, `signals`, `model_registry`, `data_quality_checks`, `corporate_actions`, `technical_indicators`, `pattern_events`, `trading_setups`, `backtest_runs`, `backtest_trades`, `news_events`, `company_sources`, `event_impacts`, `chart_annotations`, `reports`, `audit_logs`, `human_approvals`, `automation_rules`, `bots`, `bot_logs`, and `paper_trades`.

Timescale hypertables are created by migrations for `ohlcv_bars`, `technical_indicators`, and `pattern_events`. MinIO stores generated report artifacts, backup payloads, and MLflow artifacts. Redis stores Celery queue state and selected task telemetry. `stockai_training.db` is a local SQLite offline training cache managed by `market_ai/data/training_store.py`, `scripts/download_training_data.py`, `scripts/audit_training_cache.py`, and `scripts/repair_training_cache.py`.

An optional storage adapter layer (`market_ai/storage/adapters/`) provides fail-closed DuckDB and Parquet backends for offline analytical snapshots and batch exports. Adapters gate availability via `importlib.util.find_spec` and raise `RuntimeError` when dependencies are absent, keeping the default training-cache paths unchanged. The audit CLI (`scripts/audit_training_cache.py`) exposes these via `--snapshot-backend none|parquet|duckdb`.

Phase 50 adds three more optional adapter families that are intentionally decoupled from the default runtime path: forecasting and feature extraction (`market_ai/forecasting/adapters/`), ML research (`market_ai/research/adapters/`), and visualization backends (`market_ai/visualization/adapters/`). These packages expose registries and fail-closed adapters for `statsmodels`, `prophet`, `tsfresh`, `mlfinlab`, `pycaret`, `plotly`, `bokeh`, `dash`, `streamlit`, and `panel`, but none are wired into the default frontend or model execution path unless the dependency is installed and the caller opts in.

Diagram source: `docs/diagrams/data_storage_map.mmd`.

## Background Processing

Celery is configured in `services/worker/celery_app.py` with Redis as broker and result backend. Scheduled jobs include:

| Schedule key | Task |
|---|---|
| `ingest-us-equities-daily` | `services.worker.tasks.ingest_us_equities.ingest_all_us_equities` |
| `ingest-india-equities-daily` | `services.worker.tasks.ingest_indian_equities.ingest_all_india_equities` |
| `ingest-crypto-4h` | `services.worker.tasks.ingest_crypto.ingest_all_crypto` |
| `validate-india-eod-daily` | `services.worker.tasks.validate_india_eod.validate_india_eod` |
| `check-feature-drift-daily` | `services.worker.tasks.check_drift.run_drift_check` |
| `database-backup-daily` | `services.worker.tasks.maintenance.run_db_backup` |
| `model-retraining-weekly` | `services.worker.tasks.training.retrain_all_models` |
| `generate-daily-report` | `tasks.generate_daily_report` |
| `scan-and-generate-setups` | `services.worker.tasks.find_setups.scan_and_generate_setups` |
| `periodic-news-ingestion` | `tasks.ingest_news` |
| `generate-daily-signals` | `services.worker.tasks.generate_signals.generate_daily_signals` |
| `process-corporate-actions-daily` | `services.worker.tasks.corporate_actions.process_pending_actions` |
| `auto-trade-signal-scan` | `auto_trade_scan` |
| `auto-trade-close-check` | `auto_trade_close_check` |
| `run-pipeline-once` | `services.worker.tasks.pipeline.run_pipeline_once` |

### Single-Run Batch Pipeline Orchestration

The platform coordinates end-to-end data processing through a single unified pipeline run (`PipelineOrchestrator`), tracking state and stage outcomes in `pipeline_runs` and `pipeline_asset_results`. Each stage (ingestion, quality, features, setups, predictions, signals, paper trading) is computed once per run, enforcing idempotency via unique constraints (`uq_prediction_snapshot`, `uq_signal_snapshot`, `uq_feature_snapshot`) and input hashing (`input_hash`). Downstream consumers (APIs, dashboards, and `DecisionAgent`) read saved results by default, recomputing only when data is missing, stale beyond `freshness_minutes`, or explicitly forced.

## Frontend Design

The dashboard is a static Nginx-served vanilla JS/CSS app. `services/frontend/index.html` defines views for dashboard, asset registry, models, automation, alerts, paper trades, system/governance, reports, and index constituents. `services/frontend/app.js` uses `API_BASE = "/api/v1"`, integrates Lightweight Charts, handles symbol search and command palette behavior, calls reasoning/model/report/ingest endpoints, and renders paper-trade/automation/system views.

The frontend Nginx config serves static assets and reverse-proxies `/api/` to the FastAPI service on the Docker network.

Optional visualization adapters introduced in Phase 50 do not replace the existing frontend. They provide an abstraction for future report rendering and alternate research/dashboard surfaces while preserving the current Nginx-served vanilla JS dashboard as the default user interface.

## Security, Governance, and Operations

Authentication uses JWT and role/scopes in `market_ai/security/auth.py`; production routers are guarded by `get_current_user`. Audit events are written through `audit_logs` and dedicated audit helpers. News fetching is protected by SSRF checks and an allowlist. Data-license mode blocks intraday requests in internal mode. Model promotion and human approval paths are captured through model registry, audit logs, and governance endpoints.

Operational health is exposed through `/health`, `/api/v1/system/health/deep`, and `/metrics`. Prometheus scrapes the API and Grafana is provisioned from `monitoring/grafana/provisioning`. Database backup and restore scripts live in `scripts/db_backup.py` and `scripts/db_restore.py`, with maintenance guidance in `docs/MAINTENANCE_MANUAL.md`.

## Current-State Gaps Against Future Trading Platform Spec

`docs/FULL_TRADING_PLATFORM_SPECIFICATION.md` describes a broader future trading product. The current repository implements the research/paper-trading subset, not the full brokerage terminal.

| Future-platform area | Current state | Gap or constraint |
|---|---|---|
| Real order placement | Hard-blocked by settings and product boundary | Requires broker OMS, compliance checks, account linkage, order audit, and explicit removal of safety blocks |
| Live market depth and options chain | Not implemented as production data services | Requires licensed realtime feeds, OI/Greeks/PCR/Max Pain schemas, and UI surfaces |
| Mobile and desktop apps | Static web dashboard only | Requires separate clients or responsive rebuild beyond current static dashboard |
| Advanced order types | Paper-trading simulation only | Requires broker-specific adapters and failure handling |
| Community features and multi-device sync | Not present | Out of current MVP scope |
| Realtime streaming prices | Dashboard pulls API data and uses task status polling | Requires licensed streaming feed, websocket contract, replay/backpressure design |
| Production CI/CD | Local-first quality gate only | Remote CI provider is not assumed by `docs/PROJECT_PROCESS.md` |
| Full runtime observability | Prometheus/Grafana basics and deep health exist | Alert routing, SLOs, and incident automation are partial |

## Validation Package

Traceability matrix: `docs/ARCHITECTURE_TRACEABILITY.md`  
Process-flow documentation: `docs/PROCESS_FLOWS.md`  
Diagram sources:

- `docs/diagrams/container_architecture.mmd`
- `docs/diagrams/module_map.mmd`
- `docs/diagrams/data_storage_map.mmd`
- `docs/diagrams/end_to_end_process_flows.mmd`

## Known Issues and Remediation (May 2026)

During autonomous end-to-end testing, several operational issues were identified and remediated:

1. **Asset Registry Sorting**: Table sorting was unresponsive for the "Latest Price" column because the header text "Latest Price" resulted in a lookup for "latest price" instead of "latest_price". This has been fixed in `app.js`.
2. **UI Layout (Toasts)**: Toast notifications in the bottom-right corner obscured the "Technical Summary" box. The toast container has been moved to the bottom-left corner in `style.css`.
3. **Paper Trades Simulation**: The `/sim-trigger` endpoint failed to create trades if no active signals existed in the database. A fallback mechanism was added to create a dummy trade if no signals are available, ensuring the button works for simulation purposes.
4. **Reports Preview**: Inline report previews failed if MinIO was unreachable or the file was missing. A fallback HTML response was added to show the error gracefully inside the iframe.
5. **Backtesting Failure**: Backtests could fail immediately without a clear error message in the frontend if the backend threw an unhandled exception. The backend route in `backtest.py` was wrapped in a global try-except block to ensure valid JSON error responses with `detail`.

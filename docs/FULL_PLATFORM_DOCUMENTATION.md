# StockAI - Full Platform Documentation

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Document class: reference
Canonical architecture source: `docs/ARCHITECTURE_SYSTEM_DESIGN.md`
Canonical process source: `docs/PROJECT_PROCESS.md`
Canonical audit source: `docs/PLATFORM_AUDIT_LOG.md`

This document merges all the individual documentation files for the StockAI platform into a single, comprehensive reference.

> [!NOTE]
> **Document Status:** Complete & Verified  
> **Last Updated:** 2026-05-16  
> **Compiled By:** Antigravity AI  


## Table of Contents
1. [Part 1: Platform Overview & Architecture](#part-1-platform-overview--architecture)
2. [Part 2: Feature Specifications](#part-2-feature-specifications)
    - [Feature 01: Infrastructure & Docker Stack](#feature-01-infrastructure--docker-stack-deep-specification)
    - [Feature 02: Environment & Safety Gates](#feature-02-environment--safety-gates-deep-specification)
    - [Feature 03: Authentication & RBAC](#feature-03-authentication--rbac-deep-specification)
    - [Feature 04: Market Calendar Engine](#feature-04-market-calendar-engine-deep-specification)
    - [Feature 05: Market Data Ingestion Pipeline](#feature-05-market-data-ingestion-pipeline-deep-specification)
    - [Feature 06: Data Quality Engine](#feature-06-data-quality-engine-deep-specification)
    - [Feature 07: Corporate Actions Tracker](#feature-07-corporate-actions-tracker-deep-specification)
    - [Feature 08: Technical Indicator Engine](#feature-08-technical-indicator-engine-deep-specification)
    - [Feature 09: Derived Features & Pre-Calculator](#feature-09-derived-features--pre-calculator-deep-specification)
    - [Feature 10: Candlestick Pattern Engine](#feature-10-candlestick-pattern-engine-deep-specification)
    - [Feature 11: Chart Pattern Recognition Engine](#feature-11-chart-pattern-recognition-engine-deep-specification)
    - [Feature 12: Trading Setup Playbook Engine](#feature-12-trading-setup-playbook-engine-deep-specification)
    - [Feature 13: Risk-Reward Calculation Engine](#feature-13-risk-reward-calculation-engine-deep-specification)
    - [Feature 14: Backtesting & Walk-Forward Engine](#feature-14-backtesting--walk-forward-engine-deep-specification)
    - [Feature 15: News & Event Processing Engine](#feature-15-news--event-processing-engine-deep-specification)
    - [Feature 16: LLM Sentiment & Impact Classifier](#feature-16-llm-sentiment--impact-classifier-deep-specification)
    - [Feature 17: Signal Score Fusion Engine](#feature-17-signal-score-fusion-engine-deep-specification)
    - [Feature 18: Explainable Signal Builder](#feature-18-explainable-signal-builder-deep-specification)
    - [Feature 19: ML Model Lifecycle & Governance](#feature-19-ml-model-lifecycle--governance-deep-specification)
    - [Feature 20: Paper Trading & Automation Bots](#feature-20-paper-trading--automation-bots-deep-specification)
    - [Feature 21: Daily Intelligence Reports](#feature-21-daily-intelligence-reports-deep-specification)
    - [Feature 22: Notifications & Webhooks](#feature-22-notifications--webhooks-deep-specification)
    - [Feature 23: Frontend Dashboard](#feature-23-frontend-dashboard-deep-specification)
    - [Feature 24: Monitoring, Backup & DR](#feature-24-monitoring-backup--dr-deep-specification)
    - [Feature 25: Offline Training Cache System](#feature-25-offline-training-cache-system-deep-specification)
3. [Part 3: Maintenance & Operations Manual](#part-3-maintenance--operations-manual)
4. [Part 4: Architecture Traceability Matrix](#part-4-architecture-traceability-matrix)


---

## Part 1: Platform Overview & Architecture

### 1.1 System Boundary

StockAI is an internal market research platform for India equities, US equities, indices, and crypto. It ingests market and news data, validates data quality, computes indicators and patterns, evaluates setup playbooks, runs backtests and model ranking, generates explainable research signals, supports paper-trading simulations, and exposes dashboards, reports, audit trails, and operational health checks.

The current system is not a live brokerage execution platform. `ENABLE_REAL_MONEY_TRADING` and `ENABLE_AUTO_ORDER` are hard-blocked in `config/settings.py`. `ENABLE_LIVE_TRADING` defaults to false, which means decision-agent output is held at research mode unless deliberately changed. Paper trading is enabled and constrained by low-risk controls.

### 1.2 Runtime Architecture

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

### 1.3 API Surface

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

### 1.4 Core Modules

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
| Automation | `market_ai/automation/*` | Rules, DCA/grid/signal bot engine, safety-checked simulated execution |
| Reporting and notifications | `market_ai/reporting/*`, `market_ai/reports/*`, `market_ai/notifications/*` | Daily reports, HTML/JSON/Markdown artifacts, Telegram/webhook dispatch |
| Monitoring | `market_ai/monitoring/*`, `services/api/main.py` | Drift checks, Prometheus counters/histograms, deep health checks |

### 1.5 Data and Storage Design

The canonical online store is PostgreSQL plus TimescaleDB. The ORM model list in `market_ai/db/models.py` currently defines these tables:

`users`, `assets`, `ohlcv_bars`, `data_source_audit`, `features`, `predictions`, `signals`, `model_registry`, `data_quality_checks`, `corporate_actions`, `technical_indicators`, `pattern_events`, `trading_setups`, `backtest_runs`, `backtest_trades`, `news_events`, `company_sources`, `event_impacts`, `chart_annotations`, `reports`, `audit_logs`, `human_approvals`, `automation_rules`, `bots`, `bot_logs`, and `paper_trades`.

Timescale hypertables are created by migrations for `ohlcv_bars`, `technical_indicators`, and `pattern_events`. MinIO stores generated report artifacts, backup payloads, and MLflow artifacts. Redis stores Celery queue state and selected task telemetry. `stockai_training.db` is a local SQLite offline training cache managed by `market_ai/data/training_store.py`, `scripts/download_training_data.py`, `scripts/audit_training_cache.py`, and `scripts/repair_training_cache.py`.

### 1.6 Background Processing & Pipeline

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

#### Single-Run Batch Pipeline Orchestration

Rather than executing independent stages haphazardly, the platform coordinates processing via a centralized Celery batch pipeline (`PipelineOrchestrator`). When triggered (`POST /api/v1/pipeline/run` or scheduled job), it computes ingestion, quality, features, setups, predictions, signals, and paper trading readiness in one coordinated pass. Results are tracked in `pipeline_runs` and `pipeline_asset_results`, using input hashing and unique constraints to ensure idempotency. Reads across the platform (`DecisionAgent`, REST APIs, dashboards) follow a hybrid pattern: returning saved results instantly if fresh, and triggering recompute only when data is missing or stale.

### 1.7 Process Flows by Component

#### Market Data Ingestion

**Inputs:**
- Manual API calls through `/api/v1/ingest/*`
- Scheduled Celery ingestion tasks for US equities, Indian equities, and crypto
- CLI scripts such as `scripts/backfill_ohlcv.py`
- Registered assets from `market_ai/data/assets/symbol_registry.py` and seeded DB rows

**Flow:**
1. Resolve the user-facing symbol to an internal asset with `AssetResolver`.
2. Enforce data-license rules with `market_ai/data/compliance.py`.
3. Route to the appropriate provider through `market_ai/data/sources/source_router.py`.
4. Keep a source-attempt trail for provider fallback visibility.
5. Validate the returned OHLCV DataFrame.
6. Upsert bars into `ohlcv_bars`.
7. Write ingestion lineage into `data_source_audit`.
8. Write quality status into `data_quality_checks`.

**Outputs:**
- Time-series OHLCV data in PostgreSQL/TimescaleDB
- Audit and quality rows for downstream gating
- API responses containing source attempts and insert counts

#### Data Quality and Corporate Actions

**Inputs:**
- Newly ingested OHLCV bars
- Pending `corporate_actions` rows
- Exchange calendar expectations

**Flow:**
1. `validate_ohlcv` checks duplicate candles, invalid OHLC ranges, missing candles, stale data, outliers, and zero volume.
2. Quality results are persisted to `data_quality_checks`.
3. Corporate action tasks and system endpoints can apply or roll back pending adjustments.
4. Live quality gates prevent unsafe paper-trading actions when data quality is not acceptable.
5. Signal scoring receives a data-quality penalty or blocking reason.

**Outputs:**
- Quality states such as `clean`, `warning`, `incomplete`, `failed`, `stale`, and `adjustment_pending`
- Adjusted OHLCV state and corporate-action audit history
- Signal and paper-trade blocking decisions

#### Indicators, Features, and Patterns

**Inputs:**
- `ohlcv_bars`
- Asset type and timeframe

**Flow:**
1. `FeatureBuilder.build_and_store` loads recent daily OHLCV bars.
2. `market_ai/features/technical.py` computes indicator columns.
3. Technical indicator rows are upserted into `technical_indicators`.
4. Derived feature rows are stored in `features`.
5. Pattern modules detect candlestick, swing, reversal, continuation, and advanced geometric patterns.
6. Pattern events are written to `pattern_events`.

**Outputs:**
- Feature-store rows for model training and inference
- Indicator rows for signal/setup engines
- Pattern events for playbook scanning and chart overlays

#### Setup, Risk-Reward, and Backtesting

**Inputs:**
- Recent confirmed `pattern_events`
- Latest `technical_indicators`
- Latest OHLCV bar
- Setup templates and risk rules

**Flow:**
1. `SetupEngine.scan_and_generate_setups` finds recent confirmed patterns.
2. The 8-point checklist evaluates trend, structure, EMA alignment, support/resistance, momentum, entry candle, risk-reward, and volume.
3. Setups are classified as `validated`, `watchlist_only`, or `rejected`.
4. `SetupRiskValidator` and risk profile modules enforce RRR, duplicate, liquidity, and sizing constraints.
5. Backtesting simulates validated setups with slippage and costs, then records `backtest_runs` and `backtest_trades`.
6. Promotion eligibility is stored on backtest results and can feed human review/governance.

**Outputs:**
- `trading_setups` with entry, stop loss, targets, checklist score, star rating, and status
- Backtest metrics such as win rate, profit factor, expectancy, max drawdown, and Sharpe ratio
- Promotion candidates for governed review

#### News, Sentiment, and Event Impact

**Inputs:**
- SSRF-protected RSS feeds
- Approved company/source metadata
- Symbol mappings

**Flow:**
1. `secure_fetch_rss` validates URLs and blocks unsafe network targets.
2. `NewsProcessor` parses feeds, stores headline metadata, and deduplicates with fingerprints.
3. Sentiment/event classifiers assign sentiment, event type, source tier, and impact fields.
4. Recent news is included in signal score computation.
5. High-risk events can trigger signal warnings or rejection rules.

**Outputs:**
- `news_events`, `company_sources`, and `event_impacts`
- News and event-risk components inside signal evidence
- Report and dashboard news summaries

#### Signal Generation

**Inputs:**
- Active or watchlist setup
- Latest technical indicators
- Recent patterns
- News and event risk
- Backtest history
- Data quality status

**Flow:**
1. `SignalBuilder` loads the latest active setup.
2. `SignalScoreEngine` computes trend, momentum, volatility, volume, pattern, setup, news, and backtest components.
3. Data-quality and event-risk penalties are applied.
4. `SignalRejectionRules` blocks missing stops/targets, poor RRR, failed quality, insufficient news sources, poor backtest evidence, unconfirmed patterns, conflicts, and high-risk events.
5. The signal contract normalizes `BUY`, `SELL`, `HOLD`, and `AVOID`.
6. A mandatory evidence payload is persisted in `signals`.
7. Non-rejected signals dispatch Telegram/webhook notifications when configured.

**Outputs:**
- Explainable research signals with `action_class` of `PASS`, `WARN`, or `REJECT`
- Evidence and score components for auditability
- Notification attempts for non-rejected signals

#### ML Training, Inference, and Governance

**Inputs:**
- Wide features from `features`
- Offline training cache from `stockai_training.db`
- Model training requests or scheduled weekly retraining

**Flow:**
1. Feature data is loaded through `FeatureBuilder.load_wide`.
2. `/api/v1/models/train` or Celery retraining tasks train selected model families.
3. Model modules write metrics and artifact URIs to `model_registry`.
4. MLflow tracks runs and artifacts through the configured tracking URI.
5. Governance endpoints update lifecycle state, promote champions, demote older active models, and write audit logs.
6. `DecisionAgent` loads active model artifacts where available, computes ensemble predictions, applies sentiment and risk evaluation, and persists an audited decision signal.

**Outputs:**
- `model_registry` entries
- MLflow artifacts
- `predictions` and `signals` where applicable
- Audit logs for training, status changes, and promotion

#### Reports and Notifications

**Inputs:**
- Assets, latest OHLCV, data quality, setups, news, signals, model registry, audit logs, and paper trades

**Flow:**
1. Report tasks or `/api/v1/reports/daily/generate` invoke report generation.
2. Report generators compile daily intelligence data.
3. Markdown, JSON, and interactive HTML artifacts are written locally and/or uploaded to MinIO.
4. Report metadata is persisted in `reports`.
5. Signal notifier dispatches Telegram and webhook payloads when configured.

**Outputs:**
- Daily intelligence reports
- Report metadata and artifact pointers
- User-facing dashboard report browser and preview

#### Paper Trading and Automation

**Inputs:**
- Latest executable research signals
- Bot definitions and automation rules
- Current price supplied by API or bot scan
- Live quality gate state

**Flow:**
1. `/api/v1/paper-trades/trigger` selects a requested or latest BUY/SELL signal.
2. Live quality gates must allow the trade.
3. A low-risk signal bot is loaded or created.
4. Risk profile checks validate action class, entry, stop, target, daily limits, open trades, and planned loss.
5. `paper_trades` and `bot_logs` records are written.
6. Kill switch and bot lock endpoints can pause bots, close open paper trades, and prevent configuration changes.
7. Scheduled auto-trade tasks can scan and close paper trades in simulation mode.

**Outputs:**
- Simulated paper trades only
- Bot logs and dashboard PnL summaries
- Safety-state visibility in the frontend

### 1.8 Frontend Design

The dashboard is a static Nginx-served vanilla JS/CSS app. `services/frontend/index.html` defines views for dashboard, asset registry, models, automation, alerts, paper trades, system/governance, reports, and index constituents. `services/frontend/app.js` uses `API_BASE = "/api/v1"`, integrates Lightweight Charts, handles symbol search and command palette behavior, calls reasoning/model/report/ingest endpoints, and renders paper-trade/automation/system views.

The frontend Nginx config serves static assets and reverse-proxies `/api/` to the FastAPI service on the Docker network.

### 1.9 Security, Governance, and Operations

Authentication uses JWT and role/scopes in `market_ai/security/auth.py`; production routers are guarded by `get_current_user`. Audit events are written through `audit_logs` and dedicated audit helpers. News fetching is protected by SSRF checks and an allowlist. Data-license mode blocks intraday requests in internal mode. Model promotion and human approval paths are captured through model registry, audit logs, and governance endpoints.

Operational health is exposed through `/health`, `/api/v1/system/health/deep`, and `/metrics`. Prometheus scrapes the API and Grafana is provisioned from `monitoring/grafana/provisioning`. Database backup and restore scripts live in `scripts/db_backup.py` and `scripts/db_restore.py`, with maintenance guidance in `docs/MAINTENANCE_MANUAL.md`.

### 1.10 Current-State Gaps Against Future Trading Platform Spec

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

### 1.11 Known Issues and Remediation (May 2026)

During autonomous end-to-end testing, several operational issues were identified and remediated:

1. **Asset Registry Sorting**: Table sorting was unresponsive for the "Latest Price" column because the header text "Latest Price" resulted in a lookup for "latest price" instead of "latest_price". This has been fixed in `app.js`.
2. **UI Layout (Toasts)**: Toast notifications in the bottom-right corner obscured the "Technical Summary" box. The toast container has been moved to the bottom-left corner in `style.css`.
3. **Paper Trades Simulation**: The `/sim-trigger` endpoint failed to create trades if no active signals existed in the database. A fallback mechanism was added to create a dummy trade if no signals are available, ensuring the button works for simulation purposes.
4. **Reports Preview**: Inline report previews failed if MinIO was unreachable or the file was missing. A fallback HTML response was added to show the error gracefully inside the iframe.
5. **Backtesting Failure**: Backtests could fail immediately without a clear error message in the frontend if the backend threw an unhandled exception. The backend route in `backtest.py` was wrapped in a global try-except block to ensure valid JSON error responses with `detail`.

---

## Part 2: Feature Specifications

### Feature 01: Infrastructure & Docker Stack (Deep Specification)

#### Overview

StockAI runs as a fully containerized microservices platform orchestrated by Docker Compose. The architecture enforces strict **public/private network segregation** — only the Frontend Dashboard and FastAPI API are exposed externally. All backend services (PostgreSQL, Redis, MinIO, MLflow, Celery, Flower, Prometheus, Grafana) communicate exclusively over an isolated private Docker network.

This design prevents accidental exposure of database credentials, internal APIs, and model-tracking interfaces to unauthorized external access.

---

#### Architecture & Data Flow

```mermaid
graph TB
    subgraph Public Network - 172.21.0.0/16
        FE[Frontend Dashboard :3005]
        API[FastAPI API :8000]
        FL[Flower :5555]
        GR[Grafana :3002]
    end

    subgraph Private Network - 172.28.0.0/16
        PG[(PostgreSQL + TimescaleDB :5432)]
        RD[(Redis :6379)]
        MN[(MinIO :9000)]
        ML[MLflow :5001]
        CW[Celery Worker]
        CB[Celery Beat]
        IW[India Data Worker]
        CR[Crypto Data Worker]
        PR[Prometheus :9090]
    end

    FE -->|Reverse Proxy /api/| API
    API --> PG
    API --> RD
    API --> MN
    API --> ML
    CB -->|Schedules| CW
    CW --> PG
    CW --> RD
    CW --> MN
    PR -->|Scrapes /metrics| API
    GR --> PR
```

---

#### Detailed Configuration Specifications

##### Network Configuration (Docker Compose)

```yaml
networks:
  public-network:
    driver: bridge
    ipam:
      config:
        - subnet: 172.21.0.0/16
  private-network:
    driver: bridge
    internal: true # STRICT ISOLATION: No outbound internet from pure private nodes unless NAT is configured
    ipam:
      config:
        - subnet: 172.28.0.0/16
```

##### Named Volumes & Persistence

Data durability is managed through Docker named volumes. Backups target these volumes.

| Volume | Service | Mount Path | Retention Policy | Backup Strategy |
|---|---|---|---|---|
| `postgres_data` | PostgreSQL | `/var/lib/postgresql/data` | Indefinite | Daily `pg_dump` to MinIO |
| `redis_data` | Redis | `/data` | Ephemeral (Tasks) | None required |
| `minio_data` | MinIO | `/data` | Indefinite | S3 Replication (Future) |
| `mlflow_data` | MLflow | `/data` | Indefinite | File-level sync |
| `grafana_data` | Grafana | `/var/lib/grafana` | Config-based | Dashboard JSON exports |

---

#### Technical Specifications: Service Matrix

| Service | Image/Dockerfile | Exposed Ports | Health Check Command | Memory Limit |
|---|---|---|---|---|
| `api` | `Dockerfile` (Python 3.11) | `8000:8000` | `curl -f http://localhost:8000/api/v1/health` | 2GB |
| `postgres`| `timescale/timescaledb:latest-pg16` | None (Private) | `pg_isready -U stockai -d stockai` | 4GB |
| `redis` | `redis:7-alpine` | None (Private) | `redis-cli ping` | 1GB |
| `minio` | `minio/minio:latest` | `127.0.0.1:9001:9001` (Console)| `curl -f http://localhost:9000/minio/health/live` | 2GB |
| `celery` | `Dockerfile.worker` | None | `celery inspect ping -A services.worker.celery_app` | 4GB |

##### Example CLI Execution

**Starting the stack:**
```bash
> docker compose up -d --build
[+] Running 14/14
 ✔ Network stock-market_private-network  Created
 ✔ Network stock-market_public-network   Created
 ✔ Container stockai_redis               Started
 ✔ Container stockai_postgres            Started
 ...
```

**Verifying Health:**
```bash
> curl http://localhost:8000/api/v1/system/health/deep
```
```json
{
  "status": "healthy",
  "components": {
    "postgres": {"status": "up", "latency_ms": 4.2},
    "redis": {"status": "up", "latency_ms": 1.1},
    "minio": {"status": "up", "latency_ms": 12.5}
  },
  "timestamp": "2026-05-12T14:30:00Z"
}
```

---

#### Code-Level Implementation Details

##### FastAPI Lifecycle Events (Startup/Shutdown)

```python
# services/api/main.py
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup Phase
    logger.info("Initializing database connection pools...")
    await db_manager.connect()
    
    logger.info("Verifying Redis connectivity...")
    await redis_client.ping()
    
    logger.info("Validating Safety Gates...")
    validate_safety_gates(settings) # Raises ValueError if Real Money is enabled
    
    yield # Application Runs Here
    
    # Shutdown Phase
    logger.info("Closing database connections...")
    await db_manager.disconnect()
    logger.info("Application shutdown complete.")
```

---

#### UI / UX Design Specifications

While infrastructure is backend-heavy, its status is reflected on the **System Operations (`#systemView`)** dashboard.

##### Design Tokens (CSS Variables)

| Token | Hex / Value | Purpose |
|---|---|---|
| `--status-healthy` | `#10b981` (Green) | Component is up and latency < 50ms |
| `--status-degraded` | `#f59e0b` (Amber) | Component is up but latency > 50ms |
| `--status-down` | `#ef4444` (Red) | Component health check failed |
| `--panel-bg` | `rgba(15, 23, 42, 0.6)` | Glassmorphism base background |

##### User Interaction Flow: System Dashboard

1. **On Load:** Skeleton loaders pulse in the `#infrastructureStatus` grid.
2. **API Call:** Frontend fetches `/api/v1/system/health/deep`.
3. **Success State:** Skeletons are replaced by stylized cards for Postgres, Redis, MinIO, and Celery. A glowing green dot indicates `status-healthy`.
4. **Error State:** If the API call times out or returns 503, the entire panel borders pulse red (`--status-down`), and a Toast notification appears: "Critical: Backend Services Unreachable."

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **PostgreSQL Connection Pooling:** Currently relying on `asyncpg` default pool. **Improvement:** Introduce `PgBouncer` as a dedicated sidecar container to handle high-concurrency connection scaling when scaling the FastAPI instances horizontally.
2. **Redis Persistence:** Redis is currently ephemeral. **Improvement:** Configure `appendonly yes` (AOF) in `redis.conf` to prevent Celery task loss during unexpected container restarts.
3. **Secret Management:** `.env` files are mounted directly. **Improvement:** Migrate to Docker Secrets or HashiCorp Vault for injecting credentials securely at runtime.

##### UI/UX Roadmap

1. **Live Log Streaming:** Add a WebSocket endpoint to stream Docker container logs (`docker logs -f stockai_api`) directly into a terminal-like window on the System Operations dashboard.
2. **Container Restart Buttons:** Allow Admins to restart specific worker containers directly from the UI without needing SSH access.

---

### Feature 02: Environment & Safety Gates (Deep Specification)

#### Overview

StockAI uses a **Pydantic-powered configuration system** that loads all environment variables from `.env`, validates types and constraints at startup, and enforces hard-coded safety gates that prevent real-money trading and automatic order placement. If any safety gate is violated, the application immediately raises a `ValueError` and halts execution — there is no override mechanism.

---

#### Architecture & Data Flow

```mermaid
graph LR
    ENV[".env File"] -->|Loaded at boot| PS["Pydantic Settings"]
    PS -->|field_validator| SG{"Safety Gate Validators"}
    SG -->|PASS| APP["Application Boot"]
    SG -->|FAIL: ValueError| HALT["Immediate Halt"]
    APP -->|Runtime check| VSG["validate_safety_gates()"]
    VSG -->|PASS| RUN["Normal Operation"]
    VSG -->|FAIL| CRASH["Crash with Error"]
```

---

#### Detailed Configuration Specifications

##### Core Environment Schema

```env
# Example .env layout
APP_ENV=local
API_PORT=8000

# Safety Gates (MUST BE FALSE IN MVP)
ENABLE_REAL_MONEY_TRADING=false
ENABLE_AUTO_ORDER=false
ENABLE_PAPER_TRADING=true

# Database
POSTGRES_USER=stockai
POSTGRES_PASSWORD=stockai_secret
POSTGRES_DB=stockai_db
POSTGRES_HOST=postgres
POSTGRES_PORT=5432

# External API Keys (Optional based on data sources used)
ALPHA_VANTAGE_API_KEY=YOUR_KEY
FRED_API_KEY=YOUR_KEY
```

---

#### Code-Level Implementation Details

##### Source File: `config/settings.py`

The system relies on Pydantic `BaseSettings` for strict type enforcement and pre-initialization validation.

```python
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from functools import lru_cache

class Settings(BaseSettings):
    app_env: str = Field(default="local")
    
    # Safety Gates
    enable_paper_trading: bool = Field(default=True)
    enable_real_money_trading: bool = Field(default=False)
    enable_auto_order: bool = Field(default=False)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("enable_real_money_trading", mode="before")
    def block_real_money(cls, v: Any) -> bool:
        """CRITICAL: Hard-blocks any attempt to enable real money trading."""
        # Convert string representations of true to boolean
        if str(v).lower() in ("true", "1", "yes", "t"):
            raise ValueError("CRITICAL SAFETY VIOLATION: ENABLE_REAL_MONEY_TRADING cannot be set to true. Platform is restricted to paper trading.")
        return False

    @field_validator("enable_auto_order", mode="before")
    def block_auto_order(cls, v: Any) -> bool:
        if str(v).lower() in ("true", "1", "yes", "t"):
            raise ValueError("CRITICAL SAFETY VIOLATION: ENABLE_AUTO_ORDER cannot be set to true.")
        return False

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    # Secondary runtime double-check
    if settings.enable_real_money_trading or settings.enable_auto_order:
        raise ValueError("CRITICAL SAFETY VIOLATION detected at runtime.")
    return settings
```

##### Example Output: Boot Sequence Failure

If a developer mistakenly sets `ENABLE_REAL_MONEY_TRADING=true` in `.env`:

```bash
> docker compose up api
stockai_api | INFO:     Loading configuration...
stockai_api | pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
stockai_api | enable_real_money_trading
stockai_api |   Value error, CRITICAL SAFETY VIOLATION: ENABLE_REAL_MONEY_TRADING cannot be set to true. [type=value_error, input_value='true', input_type=str]
stockai_api exited with code 1
```

---

#### API & Data Contracts

##### Endpoint: `GET /api/v1/system/info`

Exposes the current environment status to the frontend. Note that secrets and API keys are strictly omitted.

**Response Payload (JSON):**
```json
{
  "app_name": "StockAI Platform",
  "version": "1.0.0",
  "environment": "local",
  "safety_gates": {
    "paper_trading_enabled": true,
    "real_money_trading_blocked": true,
    "auto_order_blocked": true
  },
  "timezone": "Asia/Kolkata"
}
```

---

#### UI / UX Design Specifications

##### System Operations Panel (`#systemView`)

The safety gates must be visibly confirmed to the user on the System Operations dashboard.

##### Design Tokens

| Token | Hex / Value | Purpose |
|---|---|---|
| `--gate-secure-bg` | `rgba(16, 185, 129, 0.1)` | Subtle green background for secured gates |
| `--gate-secure-border`| `rgba(16, 185, 129, 0.4)` | Green border |
| `--gate-icon-color` | `#34d399` | Icon color for locked safety gate (Lock Icon) |

##### User Interaction Flow
1. **On Load:** Frontend fetches `/api/v1/system/info`.
2. **Rendering:** The "Safety & Compliance" widget renders a list of gates.
3. **Visual State:** 
    - `Real Money Trading: BLOCKED` (Displays a green lock icon `🔒`, utilizing `--gate-secure-bg`).
    - `Auto Order Execution: BLOCKED` (Displays a green lock icon `🔒`).
    - `Paper Trading: ACTIVE` (Displays a blue toggle icon).
4. **UX Detail:** Hovering over the `BLOCKED` badge triggers a tooltip: *"Hard-coded safety constraint. Requires source code modification to bypass."*

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Dynamic Configuration Reloading:** Currently, `.env` changes require a full container restart because `get_settings()` uses `lru_cache()`. **Improvement:** Implement a `SIGHUP` signal handler or an Admin API endpoint `/api/v1/system/reload-config` to clear the LRU cache and re-read the `.env` file without dropping active HTTP connections.
2. **API Key Rotation Tracking:** **Improvement:** Add database tracking for external API keys (e.g., AlphaVantage) to monitor expiration dates and rate-limit exhaustion, triggering a Telegram alert before the key fails.

##### UI/UX Roadmap

1. **Environment Badge:** Add a persistent, un-dismissible floating badge in the top right corner of the dashboard stating `[ENV: LOCAL] - PAPER TRADING ONLY`. If `APP_ENV=prod` but real money is blocked, it shows `[ENV: PROD] - SIMULATION MODE`.

---

### Feature 03: Authentication & RBAC (Deep Specification)

#### Overview

StockAI implements a **JWT-based authentication system** with **role-based access control (RBAC)** to protect all sensitive operations. The system supports three roles — `admin`, `user`, and `read_only` — each with precisely scoped permissions. All authentication events (login, failure, token validation) are audit-logged for compliance.

---

#### Architecture & Data Flow

```mermaid
graph LR
    CLIENT[Client Request] -->|Username + Password| AUTH["/api/v1/auth/token"]
    AUTH -->|Validates credentials| DB[(Users Table)]
    DB -->|User record| AUTH
    AUTH -->|Generates JWT| TOKEN["JWT Access Token"]
    TOKEN -->|Bearer header| PROTECTED[Protected Endpoints]
    PROTECTED -->|Extracts & validates| RBAC{"RBAC Check"}
    RBAC -->|Authorized| HANDLER[Request Handler]
    RBAC -->|Forbidden 403| REJECT[Reject]
    HANDLER -->|Audit log| AUDIT[(audit_logs)]
```

---

#### Detailed Configuration Specifications

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | `super_secret_dev_key_for_jwt` | HMAC SHA-256 signing secret. MUST be changed in production. |
| `ALGORITHM` | `HS256` | JWT signing algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Token Time-To-Live (TTL). Short TTL limits exposure of compromised tokens. |

##### Role Permissions Matrix

| Endpoint / Action | `read_only` | `user` | `admin` |
|---|:---:|:---:|:---:|
| `GET /api/v1/features/*` | ✅ | ✅ | ✅ |
| `POST /api/v1/ingest/*` | ❌ | ✅ | ✅ |
| `POST /api/v1/paper/execute/*`| ❌ | ✅ | ✅ |
| `POST /api/v1/models/*/train` | ❌ | ❌ | ✅ |
| `POST /api/v1/models/*/promote`| ❌ | ❌ | ✅ |

---

#### Code-Level Implementation Details

##### Source File: `services/api/routers/auth.py`

```python
from datetime import datetime, timedelta
from jose import jwt, JWTError
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Generates the JWT with role claims."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=60)
        
    to_encode.update({"exp": expire})
    # data expects {"sub": username, "role": user_role}
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm="HS256")
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)):
    """Dependency for extracting and validating the JWT."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        if username is None or role is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
        
    user = await get_user_by_username(db, username=username)
    if user is None or not user.is_active:
        raise credentials_exception
    return user

def require_role(allowed_roles: list[str]):
    """Closure for generating RBAC dependencies."""
    def role_checker(current_user: User = Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Requires one of: {allowed_roles}"
            )
        return current_user
    return role_checker

# Example usage:
# @router.post("/promote", dependencies=[Depends(require_role(["admin"]))])
```

---

#### API & Data Contracts

##### Request: `POST /api/v1/auth/token`
Uses `application/x-www-form-urlencoded` standard for OAuth2 compatibility.

**Payload:**
```text
username=admin&password=mysecurepassword
```

##### Response: Success
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "role": "admin",
  "expires_in": 3600
}
```

---

#### UI / UX Design Specifications

##### Login Screen Flow

1. **Initial State:** User is presented with a centralized login modal (`#loginModal`). Background is heavily blurred `backdrop-filter: blur(20px)`.
2. **Interaction:** User inputs credentials and hits "Login".
3. **Loading State:** The login button text changes to a spinner SVG, and the button is disabled to prevent double submission.
4. **Error Handling (401):** If credentials fail, the input fields gain a red border (`--bearish-red: #ef4444`) and shake slightly using a CSS keyframe animation (`animation: shake 0.4s ease`). A toast notification displays "Invalid username or password."
5. **Success (200):** Token is saved to `sessionStorage` (preventing persistent cross-tab hijacking vs `localStorage`). The modal fades out (`opacity: 0; transition: opacity 0.3s`), and `switchView('dashboard')` is triggered.

##### Token Expiry Handling

If a background API call returns `401 Unauthorized`:
1. The UI immediately halts the current action.
2. `sessionStorage.removeItem('access_token')` is called.
3. The `#loginModal` is re-rendered over the current view with a toast: "Session expired. Please log in again."

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Token Refresh Mechanism:** Currently, users must re-enter passwords every 60 minutes. **Improvement:** Implement a `/auth/refresh` endpoint using a long-lived HTTP-only, Secure cookie containing a `refresh_token`. The frontend can silently refresh the short-lived JWT in the background.
2. **Brute Force Protection:** **Improvement:** Implement rate-limiting via Redis on the `/auth/token` endpoint (e.g., max 5 attempts per IP per 10 minutes) to prevent password guessing.

##### UI/UX Roadmap

1. **Role-Based UI Toggles:** Currently, the UI might show an "Execute Trade" button to a `read_only` user, only to fail with a 403 when clicked. **Improvement:** Read the `role` from the JWT payload payload upon login and actively hide/disable DOM elements (buttons, forms) that the user does not have permission to use.

---

### Feature 04: Market Calendar Engine (Deep Specification)

#### Overview

The Market Calendar Engine ensures that StockAI's data ingestion, indicator computation, and signal generation tasks only execute on valid trading days. It maintains holiday tables for **NSE, BSE, NYSE, and NASDAQ**, detects half-day sessions, and prevents wasteful or incorrect ingestion on non-trading days.

All timestamps in the system follow a strict **dual-timestamp model**: the source exchange timestamp is stored separately from the system fetch timestamp, and all data is normalized to UTC internally while displayed in local exchange time on the dashboard.

---

#### Architecture & Data Flow

```mermaid
graph TD
    BEAT[Celery Beat Scheduler] -->|Checks calendar| CAL{Market Calendar Engine}
    CAL -->|Trading Day| INGEST[Trigger Ingestion Task]
    CAL -->|Holiday/Weekend| SKIP[Skip Task]
    INGEST -->|UTC Timestamp| DB[(market_data)]
    DB -->|Display| DASH[Dashboard - Local Time]
```

---

#### Detailed Configuration Specifications

##### Supported Exchanges & Market Hours

| Exchange | Timezone | Open (Local) | Close (Local) | UTC Offset |
|---|---|---|---|---|
| NSE / BSE | `Asia/Kolkata` | 09:15 | 15:30 | +05:30 |
| NYSE / NASDAQ | `America/New_York` | 09:30 | 16:00 | -04:00 (EDT) / -05:00 (EST) |

*Note: The engine automatically handles Daylight Saving Time (DST) transitions for US markets via the `pytz` library.*

##### Holiday JSON Structure

Holidays are stored internally (or fetched from an API) and cached.

```json
{
  "exchange": "NSE",
  "year": 2026,
  "holidays": [
    {"date": "2026-01-26", "name": "Republic Day", "type": "full"},
    {"date": "2026-03-03", "name": "Mahashivratri", "type": "full"},
    {"date": "2026-11-08", "name": "Diwali Muhurat", "type": "special", "open": "18:15", "close": "19:15"}
  ]
}
```

---

#### Code-Level Implementation Details

##### Source File: `market_ai/data/calendar.py`

```python
import pytz
from datetime import datetime, date, time
import pandas_market_calendars as mcal

class MarketCalendarEngine:
    def __init__(self):
        # Initialize pandas_market_calendars instances
        self.nyse = mcal.get_calendar('NYSE')
        self.nse = mcal.get_calendar('BSE') # BSE/NSE share identical calendars
        
    def is_trading_day(self, exchange: str, check_date: date) -> bool:
        """Determines if the given date is a valid trading session."""
        cal = self.nyse if exchange in ('NYSE', 'NASDAQ') else self.nse
        
        # Get valid days for a narrow window around check_date
        valid_days = cal.valid_days(start_date=check_date, end_date=check_date)
        return len(valid_days) > 0

    def normalize_to_utc(self, dt: datetime, exchange_tz: str) -> datetime:
        """Converts naive local time to aware UTC."""
        local_tz = pytz.timezone(exchange_tz)
        if dt.tzinfo is None:
            local_dt = local_tz.localize(dt)
        else:
            local_dt = dt
        return local_dt.astimezone(pytz.utc)

    def is_market_open_now(self, exchange: str) -> bool:
        """Real-time check if market is currently transacting."""
        cal = self.nyse if exchange in ('NYSE', 'NASDAQ') else self.nse
        now_utc = datetime.now(pytz.utc)
        
        # This handles holidays, weekends, and intraday hours automatically
        schedule = cal.schedule(start_date=now_utc.date(), end_date=now_utc.date())
        if schedule.empty:
            return False
            
        market_open = schedule.iloc[0]['market_open']
        market_close = schedule.iloc[0]['market_close']
        
        return market_open <= now_utc <= market_close
```

##### Celery Beat Integration Example

```python
# services/worker/tasks/ingestion.py
@celery_app.task
def ingest_india_eod():
    engine = MarketCalendarEngine()
    today = datetime.now(pytz.timezone('Asia/Kolkata')).date()
    
    if not engine.is_trading_day('NSE', today):
        logger.info(f"Skipping India EOD ingestion. {today} is a holiday or weekend.")
        return {"status": "skipped", "reason": "holiday"}
        
    # Proceed with ingestion...
```

---

#### UI / UX Design Specifications

##### Dashboard Market Status Widget

The UI must immediately inform the user of the market's current operating status to contextualize incoming data.

##### Design Tokens

| State | Hex Color | Text |
|---|---|---|
| Open | `#10b981` (Green) | "MARKET OPEN" |
| Closed | `#ef4444` (Red) | "MARKET CLOSED" |
| Pre/Post | `#f59e0b` (Amber) | "PRE-MARKET" / "POST-MARKET" |
| Holiday | `#64748b` (Slate) | "HOLIDAY" |

##### User Interaction Flow

1. **Navbar Display:** A small, pill-shaped badge resides in the top navigation bar.
2. **Polling:** The frontend polls `/api/v1/system/market-status` every 60 seconds.
3. **Tooltip:** Hovering over the badge displays detailed text: e.g., *"NSE closes in 2h 15m"* or *"NYSE opens tomorrow at 09:30 EST"*.
4. **Chart Timestamps:** The lightweight charting library reads the raw UTC timestamps from the API but uses `Intl.DateTimeFormat` to explicitly render labels in the user's local browser timezone, preventing temporal confusion.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Intraday Scheduling:** Currently, Celery Beat fires at static UTC times (e.g., 10:30 UTC for India EOD). If a special trading session occurs (like Diwali Muhurat trading in the evening), the static schedule misses it. **Improvement:** Implement dynamic task scheduling where the worker generates the next day's task execution times based on the calendar's exact `market_close` value.
2. **Crypto "24/7" Calendar:** Crypto markets never close, but they do experience exchange maintenance windows. **Improvement:** Integrate an exchange-status API (e.g., Binance System Status) to pause crypto ingestion during maintenance events, rather than treating it as a blind 24/7 loop that fills logs with timeout errors.

##### UI/UX Roadmap

1. **Economic Calendar Widget:** Expand the Market Calendar Engine to ingest and display macro-economic events (e.g., Fed Rate Decisions, CPI release times) directly on the chart X-axis, allowing users to visually correlate price volatility with scheduled economic data releases.

---

### Feature 05: Market Data Ingestion Pipeline (Deep Specification)

#### Overview

The Market Data Ingestion Pipeline is responsible for fetching, validating, and storing OHLCV (Open, High, Low, Close, Volume) price data for all 35 supported assets. It supports **scheduled EOD ingestion** via Celery Beat, **manual backfill** via CLI scripts and API endpoints, and **multi-market coverage** across US equities, Indian equities, global indices, and cryptocurrencies.

Data is sourced from **yfinance** (equities/indices), **CCXT** (crypto), and **CoinGecko** (crypto metadata). All ingestion events are audit-logged with provenance tracking.

---

#### Architecture & Data Flow

```mermaid
graph TD
    subgraph Triggers
        BEAT[Celery Beat Schedule]
        API[API /ingest Endpoint]
        CLI[CLI backfill_ohlcv.py]
    end

    subgraph Data Sources
        YF[yfinance API]
        CCXT[CCXT / Binance]
        CG[CoinGecko API]
    end

    BEAT --> WORKER[Celery Worker]
    API --> WORKER
    CLI --> DIRECT[Direct Execution]

    WORKER --> YF
    WORKER --> CCXT
    DIRECT --> YF

    YF --> NORM[Data Normalizer]
    CCXT --> NORM
    CG --> NORM

    NORM --> VALIDATE{Data Quality Check}
    VALIDATE -->|Clean| DB[(ohlcv_bars Hypertable)]
    VALIDATE -->|Failed| DQ[(data_quality_checks)]
    DB --> AUDIT[(data_source_audit)]
```

---

#### Detailed Configuration Specifications

##### Data Source Mappings

| Asset Type | Primary Source | Fallback Source | Rate Limit Handling |
|---|---|---|---|
| `equity_us` | `yfinance` | AlphaVantage | Exponential backoff, max 3 retries |
| `equity_india`| `yfinance` (.NS) | Bhavcopy parsing | Batch processing (1 call for 10 tickers) |
| `index` | `yfinance` | None | Strict timezone alignment |
| `crypto` | `ccxt` (Binance) | CoinGecko | Built-in CCXT rate limiter `enableRateLimit=True` |

##### Database Schema Details

**Table: `ohlcv_bars` (TimescaleDB Hypertable)**

The table uses `TimescaleDB` to automatically partition data by time for rapid time-series queries.

```sql
CREATE TABLE ohlcv_bars (
    id BIGSERIAL,
    internal_symbol VARCHAR(50) NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    open NUMERIC(12, 4) NOT NULL,
    high NUMERIC(12, 4) NOT NULL,
    low NUMERIC(12, 4) NOT NULL,
    close NUMERIC(12, 4) NOT NULL,
    volume BIGINT,
    timeframe VARCHAR(10) DEFAULT '1d',
    fetched_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (internal_symbol, timeframe, timestamp)
);

-- Convert to Hypertable partitioned by timestamp (1 month chunks)
SELECT create_hypertable('ohlcv_bars', 'timestamp', chunk_time_interval => INTERVAL '1 month');
CREATE INDEX idx_ohlcv_symbol_time ON ohlcv_bars (internal_symbol, timestamp DESC);
```

---

#### Code-Level Implementation Details

##### Source File: `market_ai/data/sources/yahoo_client.py`

This client handles rate limits and scraper protection blocks commonly encountered with `yfinance`.

```python
import yfinance as yf
import pandas as pd
import time
from typing import Optional

class YahooClient:
    def __init__(self, max_retries: int = 3):
        self.max_retries = max_retries

    def fetch_ohlcv(self, symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
        """Fetches historical data with retry logic and sanitization."""
        for attempt in range(self.max_retries):
            try:
                ticker = yf.Ticker(symbol)
                df = ticker.history(start=start_date, end=end_date, interval="1d", auto_adjust=False)
                
                if df.empty:
                    raise ValueError(f"Yahoo Finance returned empty data for {symbol}.")
                
                # Sanitize column names and types
                df = df.reset_index()
                df.rename(columns={
                    "Date": "timestamp", "Open": "open", "High": "high", 
                    "Low": "low", "Close": "close", "Volume": "volume"
                }, inplace=True)
                
                # Drop unwanted yf columns (Dividends, Stock Splits) - handled by Feature 07
                df = df[["timestamp", "open", "high", "low", "close", "volume"]]
                
                return df
                
            except Exception as e:
                logger.warning(f"Yahoo fetch failed for {symbol} (Attempt {attempt+1}): {str(e)}")
                time.sleep(2 ** attempt) # Exponential backoff: 1s, 2s, 4s
                
        raise ConnectionError(f"Failed to fetch {symbol} after {self.max_retries} attempts.")
```

---

#### API & Data Contracts

##### Request: `POST /api/v1/ingest/backfill`

Triggered via the UI to fill historical gaps.

**Payload:**
```json
{
  "internal_symbol": "US_EQ_AAPL",
  "start_date": "2025-01-01",
  "end_date": "2026-05-01",
  "timeframe": "1d"
}
```

##### Response: Success
```json
{
  "status": "success",
  "message": "Backfill completed successfully.",
  "data": {
    "internal_symbol": "US_EQ_AAPL",
    "bars_fetched": 334,
    "bars_inserted": 334,
    "duplicates_skipped": 0,
    "audit_id": 9042
  }
}
```

---

#### UI / UX Design Specifications

##### Asset Registry & Data Status View (`#registryView`)

Data ingestion status must be highly visible to administrators.

##### Design Tokens

| Component | Style |
|---|---|
| Progress Bar | `--bar-bg: #1e293b; --bar-fill: #3b82f6` (Smooth transition width) |
| Sync Badge (Stale) | `background: rgba(239, 68, 68, 0.2); color: #ef4444` |
| Sync Badge (Fresh) | `background: rgba(16, 185, 129, 0.2); color: #10b981` |

##### User Interaction Flow: Manual Backfill

1. **Action:** User clicks "Force Sync" on the AAPL row in the registry table.
2. **Confirmation:** A small modal asks, "Backfill how many days?" (Default: 30, Input: Number).
3. **Loading State:** The "Force Sync" button turns into a mini loading bar. A toast appears: "Ingestion started for US_EQ_AAPL in background worker."
4. **Completion:** The row pulses green (`animation: pulseGreen 1s ease`), and the "Last Synced" timestamp updates to "Just now."

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Data Deduplication Cost:** Currently, the code relies on the database `UNIQUE` constraint to reject duplicates during bulk inserts. While safe, this causes PostgreSQL constraint violation noise in the logs and is slightly inefficient. **Improvement:** Implement an `upsert` mechanism using `ON CONFLICT DO NOTHING` explicitly, or pre-query the max timestamp for the symbol and only fetch `start_date = max_timestamp` to reduce network payload from the data vendor.
2. **Vendor Dependency:** `yfinance` is prone to sudden breakages when Yahoo changes their API. **Improvement:** Abstract the fetcher into an Interface (`IDataProvider`) and implement secondary providers (AlphaVantage, Polygon.io) that the pipeline automatically falls back to if the primary raises `ConnectionError`.

##### UI/UX Roadmap

1. **Ingestion Heatmap:** Add a GitHub-style activity heatmap showing ingestion success/failure rates over the last 30 days per asset class, allowing admins to spot chronic vendor instability at a glance.

---

### Feature 06: Data Quality Engine (Deep Specification)

#### Overview

The Data Quality Engine validates all ingested OHLCV data against a comprehensive set of rules and assigns quality status values that control downstream processing. When data quality fails, **indicators, patterns, setups, and signals are automatically blocked** — no manual intervention required. This prevents the platform from generating unreliable research signals based on corrupt or incomplete data.

---

#### Architecture & Data Flow

```mermaid
graph TD
    INGEST[New OHLCV Data Ingested] --> QC{Data Quality Engine}
    QC -->|10 Validation Checks| STATUS["Quality Status Assigned"]
    STATUS -->|clean| IND[Indicator Engine]
    STATUS -->|warning| IND_WARN[Indicator Engine + Warning Badge]
    STATUS -->|failed| BLOCK_IND[❌ Block Indicators]
    STATUS -->|incomplete| BLOCK_PAT[❌ Block Patterns]
    STATUS -->|adjustment_pending| BLOCK_SETUP[❌ Block Setups]
    STATUS -->|stale| BLOCK_SIG[❌ Block Signals]
    BLOCK_IND --> DASH_WARN[Dashboard Warning]
    BLOCK_PAT --> DASH_WARN
    BLOCK_SETUP --> DASH_WARN
    BLOCK_SIG --> DASH_WARN
```

---

#### Detailed Configuration Specifications

##### Quality Status Enum

| Status | Meaning | Downstream Block Effect |
|---|---|---|
| `clean` | All validations passed | None |
| `warning` | Minor anomaly detected (e.g., volume spike) | None (Warning shown on UI) |
| `failed` | Critical validation failure (e.g., Close < Low) | **Blocks ALL downstream (Indicators, Patterns, Signals)** |
| `stale` | No fresh data received for > 2 trading days | **Blocks Signals** |
| `incomplete` | Session missing candles (intraday) | **Blocks Patterns** |
| `adjustment_pending` | Corporate action not applied | **Blocks Setups and Signals** |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/data/validation.py`

```python
import pandas as pd
from typing import Dict, List, Any

class DataQualityEngine:
    def __init__(self, outlier_std_dev: float = 4.0):
        self.outlier_std_dev = outlier_std_dev

    def validate_ohlcv(self, df: pd.DataFrame, symbol: str) -> Dict[str, Any]:
        """Runs the 10 core checks and returns a composite status."""
        issues = []
        status = "clean"
        
        # Check 3: Invalid OHLC Relationships
        invalid_ohlc = df[
            (df['high'] < df['low']) | 
            (df['open'] > df['high']) | 
            (df['open'] < df['low']) | 
            (df['close'] > df['high']) | 
            (df['close'] < df['low'])
        ]
        if not invalid_ohlc.empty:
            issues.append({"check": "invalid_ohlc", "rows_affected": len(invalid_ohlc)})
            status = "failed" # Critical failure
            
        # Check 4: Zero Volume
        zero_vol = df[df['volume'] == 0]
        if not zero_vol.empty and "crypto" not in symbol:
            issues.append({"check": "zero_volume", "rows_affected": len(zero_vol)})
            if status != "failed": status = "warning"
            
        # Check 5: Outlier Detection (Z-Score on Returns)
        df['returns'] = df['close'].pct_change()
        mean = df['returns'].mean()
        std = df['returns'].std()
        outliers = df[abs(df['returns'] - mean) > (self.outlier_std_dev * std)]
        if not outliers.empty:
            issues.append({"check": "price_outlier", "rows_affected": len(outliers)})
            if status != "failed": status = "warning"

        return {
            "status": status,
            "issues": issues,
            "issues_count": len(issues)
        }
```

##### Blocking Guard Example

```python
# market_ai/data/blocking_guard.py
def can_generate_signals(symbol: str, db: Session) -> bool:
    latest_quality = db.query(DataQuality).filter(DataQuality.symbol == symbol).order_by(desc('check_date')).first()
    if latest_quality.status in ("failed", "stale", "adjustment_pending"):
        return False
    return True
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/audit/data-sources/{symbol}`

**Response Payload (JSON):**
```json
{
  "symbol": "IN_EQ_RELIANCE",
  "latest_status": "warning",
  "last_check_time": "2026-05-12T16:05:00Z",
  "history": [
    {
      "date": "2026-05-12",
      "status": "warning",
      "issues": [{"check": "price_outlier", "rows_affected": 1}]
    },
    {
      "date": "2026-05-11",
      "status": "clean",
      "issues": []
    }
  ]
}
```

---

#### UI / UX Design Specifications

##### Dashboard Warnings

Data quality is critical and must interrupt the user's workflow if failed.

##### Design Tokens

| Token | Hex / Value | Purpose |
|---|---|---|
| `--badge-bg-warn` | `rgba(245, 158, 11, 0.2)` | Amber background for `warning` |
| `--badge-bg-fail` | `rgba(239, 68, 68, 0.2)` | Red background for `failed` |
| `--badge-bg-clean` | `rgba(16, 185, 129, 0.2)` | Green background for `clean` |

##### User Interaction Flow
1. **Global Warning Banner:** If the active symbol has a `failed` or `adjustment_pending` status, a full-width banner appears at the top of `#dashboardView` (`position: sticky`).
    - *Text:* "⚠️ Data Quality Error: Signal generation suspended for this asset. [View Details]"
2. **Setup Cards Disabled:** On the AI Alerts ledger, any pre-existing setups for a newly failed asset are grayed out (`opacity: 0.5; filter: grayscale(100%)`) with a "Data Quality Suspended" overlay.
3. **Chart Overlay:** The chart background gets a subtle diagonal striped pattern (`repeating-linear-gradient`) to visually indicate the data cannot be trusted.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Auto-Healing Mechanisms:** Currently, a `failed` status requires a manual backfill via CLI to overwrite bad data. **Improvement:** Implement an auto-healing worker. If `failed` is detected due to a bad vendor chunk, the worker automatically deletes the chunk, rotates to the fallback vendor (e.g., AlphaVantage instead of Yahoo), and re-ingests.
2. **Volume Profiling:** Check 4 simply looks for 0 volume. **Improvement:** Implement dynamic volume thresholds based on the 30-day average, flagging days where volume is < 10% of the average as `incomplete`.

##### UI/UX Roadmap

1. **Data Quality Explorer:** Add a dedicated modal where admins can view the exact raw rows that caused a failure (e.g., showing the exact timestamp where High < Low) to aid in vendor bug reporting.

---

### Feature 07: Corporate Actions Tracker (Deep Specification)

#### Overview

The Corporate Actions Tracker detects and records stock splits, bonus issues, dividends, rights issues, symbol changes, mergers, delistings, trading halts, suspensions, and spin-offs. When a corporate action is detected, historical price data is **backward-adjusted** to ensure all indicators, patterns, and backtests operate on consistent, adjusted prices.

Until adjustments are applied, the data quality status is set to `adjustment_pending`, which **blocks setup and signal generation** for the affected symbol.

---

#### Architecture & Data Flow

```mermaid
graph TD
    DETECT[Corporate Action Detected] --> DB_CA[(corporate_actions Table)]
    DB_CA -->|Pending| DQ[Data Quality = adjustment_pending]
    DQ --> BLOCK[❌ Block Setups & Signals]
    APPLY[Apply Adjustments Script] --> ADJ[Backward Price Adjustment]
    ADJ --> OHLCV[(ohlcv_bars Updated)]
    ADJ --> DQ_CLEAN[Data Quality = clean]
    DQ_CLEAN --> UNBLOCK[✅ Resume Pipeline]
```

---

#### Detailed Configuration Specifications

##### Supported Adjustment Math

| Action Type | Formula (Historical Data) | Example |
|---|---|---|
| `split` | `price = price / ratio`, `volume = volume * ratio` | 4:1 Split (Ratio 4.0) |
| `bonus` | `price = price / (1 + bonus_ratio)` | 1:1 Bonus (Ratio 1.0) |
| `dividend` | `price = price - amount` | Special cash dividend |

*Note: Regular small dividends are generally ignored unless `auto_adjust=True` is requested from the vendor.*

---

#### Code-Level Implementation Details

##### Source File: `market_ai/data/actions/adjuster.py`

```python
from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import date

class CorporateActionAdjuster:
    def __init__(self, db: Session):
        self.db = db

    def apply_split(self, symbol: str, split_date: date, ratio: float) -> int:
        """
        Backward-adjusts prices and volumes for a stock split.
        Uses raw SQL for maximum performance on TimescaleDB hypertables.
        """
        if ratio <= 0:
            raise ValueError("Split ratio must be strictly positive.")

        query = text("""
            UPDATE ohlcv_bars 
            SET 
                open = open / :ratio,
                high = high / :ratio,
                low = low / :ratio,
                close = close / :ratio,
                volume = volume * :ratio
            WHERE internal_symbol = :symbol 
              AND timestamp < :split_date
        """)
        
        result = self.db.execute(query, {
            "ratio": ratio, 
            "symbol": symbol, 
            "split_date": split_date
        })
        self.db.commit()
        
        return result.rowcount

    def apply_dividend(self, symbol: str, ex_date: date, amount: float) -> int:
        """Backward-adjusts prices for a cash dividend."""
        query = text("""
            UPDATE ohlcv_bars 
            SET 
                open = open - :amount,
                high = high - :amount,
                low = low - :amount,
                close = close - :amount
            WHERE internal_symbol = :symbol 
              AND timestamp < :ex_date
        """)
        result = self.db.execute(query, {"amount": amount, "symbol": symbol, "ex_date": ex_date})
        self.db.commit()
        return result.rowcount
```

##### Example CLI Execution

```bash
> docker compose exec api python scripts/apply_corporate_actions.py --symbol IN_EQ_RELIANCE

[INFO] Scanning for pending actions for IN_EQ_RELIANCE...
[INFO] Found 1:1 Bonus Issue effective 2026-05-10.
[INFO] Applying adjustment to historical data...
[SUCCESS] Adjusted 1,452 rows in ohlcv_bars.
[INFO] Updating data quality status to CLEAN.
[INFO] Triggering downstream indicator rebuild...
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/corporate-actions/pending`

**Response Payload (JSON):**
```json
{
  "pending_actions": [
    {
      "id": 142,
      "internal_symbol": "US_EQ_NVDA",
      "action_type": "split",
      "action_date": "2026-06-10",
      "ratio": 10.0,
      "applied": false
    }
  ]
}
```

---

#### UI / UX Design Specifications

##### Adjustment Pending State

When an asset has an unapplied corporate action, it creates a massive discontinuity in the chart (e.g., price dropping 90% overnight on a 10:1 split), which destroys all technical indicators.

##### User Interaction Flow
1. **Chart View:** If `adjustment_pending` is true, a large modal overlays the entire chart area: `backdrop-filter: blur(5px)`.
2. **Modal Content:** "Action Required: Pending Stock Split (10:1) detected. Chart rendering and signal generation are paused until historical data is adjusted."
3. **Admin Action:** An "Apply Adjustment Now" button is available (only to `admin` roles).
4. **Loading State:** Clicking it shows a progress spinner.
5. **Success:** Chart reloads seamlessly with the newly adjusted prices, and all technical indicators (which are recalculated in the background) fade back into view (`transition: opacity 0.5s ease`).

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Indicator Invalidation:** Currently, when an adjustment is applied, the downstream trigger simply deletes and rebuilds *all* indicators for that symbol. **Improvement:** Optimize the `technical_indicators` table by applying the same SQL division math to the indicator columns (e.g., `sma_20 = sma_20 / ratio`) instead of doing a full Pandas recalculation, saving significant CPU time.
2. **Vendor Pre-Adjusted Data:** `yfinance` offers `auto_adjust=True`. **Improvement:** Transition to fully relying on vendor-adjusted data, eliminating the need for manual SQL updates, though this requires re-downloading the entire history on every split.

##### UI/UX Roadmap

1. **Action Annotations:** Add vertical dashed lines on the chart (`#chartView`) at the exact `action_date` with a small 'S' (Split) or 'D' (Dividend) icon at the bottom axis, so users understand why the price history looks different from raw exchange data.

---

### Feature 08: Technical Indicator Engine (Deep Specification)

#### Overview

The Technical Indicator Engine computes a comprehensive suite of technical indicators on OHLCV data and stores results in TimescaleDB hypertables. The engine covers **moving averages** (SMA, EMA), **volatility** (Bollinger Bands), **momentum oscillators** (RSI, MACD, Stochastic, CCI), **trend indicators** (Aroon, ADX/DMI), **volume indicators** (OBV, Chaikin A/D), and **swing markers** (ZigZag). All computations are strictly validated against golden reference datasets to prevent math errors.

---

#### Architecture & Data Flow

```mermaid
graph TD
    OHLCV[(ohlcv_bars)] --> MA[Moving Averages Module]
    OHLCV --> VO[Volatility & Oscillators Module]
    OHLCV --> TV[Trend & Volume Module]
    OHLCV --> SW[Swing Detector]

    MA --> DB[(technical_indicators)]
    VO --> DB
    TV --> DB
    SW --> DB

    DB --> API["/features/{symbol}"]
    DB --> CHART[Dashboard Overlays]
    DB --> SIGNAL[Signal Score Engine]
```

---

#### Detailed Configuration Specifications

##### Indicator Mathematical Definitions

| Indicator | Core Formula / Logic |
|---|---|
| `SMA` | `Sum(Close, N) / N` |
| `EMA` | `Close * (2 / (N + 1)) + Previous EMA * (1 - (2 / (N + 1)))` |
| `Bollinger Bands`| `Mid = SMA(20)`, `Upper = Mid + (2 * StdDev(20))`, `Lower = Mid - (2 * StdDev(20))` |
| `RSI` | `100 - (100 / (1 + (AvgGain(14) / AvgLoss(14))))` |
| `MACD` | `Line = EMA(12) - EMA(26)`, `Signal = EMA(Line, 9)`, `Hist = Line - Signal` |
| `Aroon` | `Up = ((25 - Days_Since_25_High) / 25) * 100` |
| `ADX` | `Smoothed DX over 14 periods` |
| `OBV` | `If Close > Prev: +Vol. If Close < Prev: -Vol. Cumulative sum.` |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/features/volatility_oscillators.py`

The implementation strictly uses `pandas` vectorized operations for performance. Loops are forbidden.

```python
import pandas as pd
import numpy as np

def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """
    Computes Relative Strength Index using Wilder's Smoothing (not standard EMA).
    """
    delta = close.diff()
    
    # Separate gains and losses
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    
    # Wilder's smoothing requires a specific rolling logic
    # Initial averages
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()
    
    # EWM for subsequent values (alpha = 1/period)
    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()
    
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    
    # Handle division by zero (loss=0)
    rsi = rsi.fillna(100).replace([np.inf, -np.inf], 100)
    
    return rsi

def compute_bollinger_bands(close: pd.Series, period: int = 20, std_dev: float = 2.0):
    """Computes BB, returning Upper, Mid, Lower, Bandwidth, and %B."""
    mid = close.rolling(window=period, min_periods=period).mean()
    std = close.rolling(window=period, min_periods=period).std()
    
    upper = mid + (std_dev * std)
    lower = mid - (std_dev * std)
    
    # Derived metrics for ML
    bandwidth = (upper - lower) / mid
    percent_b = (close - lower) / (upper - lower)
    
    return upper, mid, lower, bandwidth, percent_b
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/features/US_EQ_AAPL`

**Response Payload (JSON):**
```json
{
  "symbol": "US_EQ_AAPL",
  "timestamp": "2026-05-12T16:00:00Z",
  "indicators": {
    "sma_20": 172.45,
    "sma_50": 168.20,
    "sma_200": 155.80,
    "rsi_14": 62.4,
    "macd": {
      "line": 2.45,
      "signal": 1.90,
      "histogram": 0.55
    },
    "bollinger": {
      "upper": 178.50,
      "lower": 166.40,
      "percent_b": 0.85
    }
  }
}
```

---

#### UI / UX Design Specifications

##### Chart Overlays & Colors

The dashboard uses a unified color language for technical indicators to reduce cognitive load.

##### Design Tokens

| Indicator | Style |
|---|---|
| `SMA 20` | `stroke: #3b82f6` (Blue), `stroke-width: 2px` |
| `SMA 50` | `stroke: #f59e0b` (Amber), `stroke-width: 2px` |
| `SMA 200`| `stroke: #ef4444` (Red), `stroke-width: 3px` |
| `Bollinger`| `fill: rgba(59, 130, 246, 0.1)`, `stroke: rgba(59, 130, 246, 0.5) dashed` |
| `MACD Hist`| `fill: #10b981` (Positive), `fill: #ef4444` (Negative) |

##### User Interaction Flow
1. **Indicator Toggle:** A side panel on the chart allows toggling indicators via checkboxes.
2. **Sub-pane Rendering:** Oscillators (RSI, MACD, OBV) render in separate panes *below* the main price chart. The grid system dynamically adjusts heights (`grid-template-rows: 3fr 1fr 1fr`).
3. **Crosshair Sync:** Moving the mouse over the price chart draws a vertical crosshair that syncs across all sub-panes, displaying exact indicator values in a floating legend at the top-left of each pane.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Incremental Computation:** Currently, `compute_all_indicators()` re-runs over a 300-day dataframe every time a new daily bar arrives. **Improvement:** Implement stateful streaming computation. Store the exact state (e.g., EWM accumulators) in Redis, and compute *only* the single newest bar in O(1) time, drastically reducing CPU usage.
2. **GPU Acceleration:** `pandas` is CPU-bound. **Improvement:** If the asset universe expands to 5,000+ symbols, swap `pandas` for `cuDF` (RAPIDS) to run the rolling calculations on GPU.

##### UI/UX Roadmap

1. **Custom Indicator Builder:** Allow users to write simple JavaScript or PineScript-like formulas in the UI to combine variables (e.g., `(RSI + MFI) / 2`) and plot them instantly.

---

### Feature 09: Derived Features & Pre-Calculator (Deep Specification)

#### Overview

The Derived Features Engine transforms raw technical indicator values into **higher-level analytical features** that capture market state, regime, and relative positioning. These derived features serve as inputs to ML models, setup evaluators, and signal scoring. Features include distance-from-moving-averages, EMA spreads, RSI zones, Bollinger squeeze detection, volume expansion states, and ADX trend strength classification.

---

#### Architecture & Data Flow

```mermaid
graph LR
    IND[(technical_indicators)] --> PRE[Feature Pre-Calculator]
    PRE --> DERIVED[Derived Feature Columns]
    DERIVED --> DB[(technical_indicators - extended)]
    DERIVED --> ML[ML Model Features]
    DERIVED --> SETUP[Setup Evaluator]
    DERIVED --> SIGNAL[Signal Score Engine]
```

---

#### Detailed Configuration Specifications

##### Feature Discretization Rules

| Derived Feature | Categorical Logic |
|---|---|
| `rsi_zone` | `oversold` (<30), `overbought` (>70), `neutral` (30-70) |
| `adx_trend_strength` | `no_trend` (<20), `weak` (20-25), `strong` (25-50), `very_strong` (>50) |
| `bollinger_squeeze`| `True` if `bandwidth < 20-day minimum bandwidth * 1.1` |
| `volume_expansion` | `True` if `volume > 1.5 * vol_sma_20` |
| `trend_alignment` | `bullish` if `ema_5 > sma_20 > sma_50 > sma_200` |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/features/feature_precalculator.py`

This module is designed to execute as a vectorizer applied across the entire dataframe at once.

```python
import pandas as pd
import numpy as np

def precalculate_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Applies vector math to generate ML-ready derived features.
    """
    # 1. Distances (Normalized percentage distance from key levels)
    # Epsilon (1e-8) prevents division by zero
    df['dist_sma_20'] = (df['close'] - df['sma_20']) / (df['sma_20'] + 1e-8) * 100
    df['dist_sma_50'] = (df['close'] - df['sma_50']) / (df['sma_50'] + 1e-8) * 100
    df['dist_sma_200'] = (df['close'] - df['sma_200']) / (df['sma_200'] + 1e-8) * 100
    
    # 2. Spreads (Cross-indicator relationships)
    df['ema_5_20_spread'] = (df['ema_5'] - df['sma_20']) / (df['sma_20'] + 1e-8) * 100
    
    # 3. Categorical Regimes (Using numpy select for speed)
    conditions_rsi = [df['rsi_14'] < 30, df['rsi_14'] > 70]
    choices_rsi = ['oversold', 'overbought']
    df['rsi_zone'] = np.select(conditions_rsi, choices_rsi, default='neutral')
    
    conditions_adx = [
        df['adx'] < 20, 
        (df['adx'] >= 20) & (df['adx'] < 25),
        (df['adx'] >= 25) & (df['adx'] < 50)
    ]
    choices_adx = ['no_trend', 'weak', 'strong']
    df['adx_trend_strength'] = np.select(conditions_adx, choices_adx, default='very_strong')
    
    # 4. State Detection
    df['volume_expansion'] = df['volume'] > (1.5 * df['volume'].rolling(20).mean())
    
    return df
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/features/derived/US_EQ_AAPL`

**Response Payload (JSON):**
```json
{
  "symbol": "US_EQ_AAPL",
  "timestamp": "2026-05-12T16:00:00Z",
  "derived_features": {
    "dist_sma_20": 2.45,
    "dist_sma_200": 15.2,
    "ema_5_20_spread": 1.1,
    "rsi_zone": "neutral",
    "adx_trend_strength": "strong",
    "volume_expansion": true,
    "trend_alignment": "bullish"
  }
}
```

---

#### UI / UX Design Specifications

##### Dashboard Setup Cards (`#dashboardView`)

Derived features summarize complex technicals into human-readable pills/badges that are displayed on trade Setup Cards.

##### Design Tokens

| Token | Hex / Value | Badge Style |
|---|---|---|
| `--badge-bullish` | `rgba(16, 185, 129, 0.2)` | Green pill with green text |
| `--badge-bearish` | `rgba(239, 68, 68, 0.2)` | Red pill with red text |
| `--badge-neutral` | `rgba(148, 163, 184, 0.2)` | Slate pill with slate text |

##### User Interaction Flow
1. **Setup Card Rendering:** When a setup is shown (e.g., Bullish Engulfing), a row of tags appears below the title.
2. **Tag Injection:** The UI reads the derived features JSON and applies tags:
   - `<span class="badge badge-bullish">Trend: Strong</span>` (From `adx_trend_strength`)
   - `<span class="badge badge-neutral">RSI: Neutral</span>` (From `rsi_zone`)
   - `<span class="badge badge-bullish">Vol Breakout</span>` (From `volume_expansion`)
3. **Hover Context:** Hovering over a badge provides the exact math: "RSI is 62.4 (Neutral zone is 30-70)".

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Categorical Encoding for ML:** ML models (like LightGBM) can handle categoricals natively, but neural networks (like the CNN-BiLSTM) require one-hot or embedding encoding. **Improvement:** Add an automatic `get_nn_tensor()` method that converts `rsi_zone='oversold'` into a one-hot vector `[1, 0, 0]` before passing data to PyTorch.
2. **Dynamic Thresholds:** Hardcoding RSI 30/70 is suboptimal for strong trends where RSI 40 is the real support. **Improvement:** Implement dynamically shifting bands (e.g., RSI standard deviation bands) to define 'oversold' relative to the current 100-day regime.

##### UI/UX Roadmap

1. **Feature Importance Heatmap:** Add an overlay on the ML view showing which of these derived features currently hold the highest SHAP value weight in the active model's decision-making process.

---

### Feature 10: Candlestick Pattern Engine (Deep Specification)

#### Overview

The Candlestick Pattern Engine detects **single-candle**, **two-candle**, and **three-candle** Japanese candlestick patterns on OHLCV data. Each detection includes prior trend context, support/resistance context, volume confirmation, momentum confirmation, a confidence score, and confirmation status. Candlestick patterns alone are **never treated as trades** — they serve as one component of the composite signal system.

---

#### Architecture & Data Flow

```mermaid
graph TD
    OHLCV[(ohlcv_bars)] --> SINGLE[Single Candle Detector]
    OHLCV --> MULTI[Multi-Candle Detector]
    SINGLE --> VALIDATE{Trend + Volume + Momentum Check}
    MULTI --> VALIDATE
    VALIDATE --> DB[(pattern_events)]
    DB --> CHART[Chart Markers]
    DB --> SETUP[Setup Evaluator]
```

---

#### Detailed Configuration Specifications

##### Strict Geometry Rules

Candlestick shapes are defined by exact mathematical ratios to prevent false positives.

| Pattern | Rule Logic |
|---|---|
| **Doji** | `Body_Size <= 0.05 * Total_Range` (Open and Close are nearly identical) |
| **Hammer** | `Lower_Wick >= 2 * Body_Size` AND `Upper_Wick <= 0.1 * Total_Range` |
| **Bullish Engulfing**| `Body(0) > Body(-1)` AND `Close(0) > Open(-1)` AND `Open(0) < Close(-1)` |
| **Morning Star** | Day 1: Strong Bear. Day 2: Gap down, small body (Doji). Day 3: Strong Bull, closing above Day 1 midpoint. |

##### Confidence Scoring Weights

Confidence (0.0 to 1.0) is a sum of boolean validations:
- **Base Geometry Perfect:** +0.50
- **Prior Trend Alignment:** +0.20 (e.g., Hammer occurs after 3 down days)
- **Volume Expansion:** +0.15 (e.g., Engulfing bar has > average volume)
- **At Support/Resistance:** +0.15

---

#### Code-Level Implementation Details

##### Source File: `market_ai/features/candlestick_multi_detectors.py`

```python
import pandas as pd
from typing import List, Dict

def detect_engulfing(df: pd.DataFrame) -> List[Dict]:
    """
    Detects Bullish and Bearish Engulfing patterns over the last 2 candles.
    """
    if len(df) < 5:
        return []

    events = []
    # Use loc to get exactly the last two rows safely
    c0 = df.iloc[-1] # Current candle
    c1 = df.iloc[-2] # Previous candle
    
    # Calculate body sizes and directions
    c0_body = abs(c0['close'] - c0['open'])
    c1_body = abs(c1['close'] - c1['open'])
    
    is_c0_bull = c0['close'] > c0['open']
    is_c1_bear = c1['close'] < c1['open']
    
    is_c0_bear = c0['close'] < c0['open']
    is_c1_bull = c1['close'] > c1['open']

    # Bullish Engulfing Logic
    if is_c1_bear and is_c0_bull and c0['close'] > c1['open'] and c0['open'] < c1['close']:
        # Trend check (must be in a downtrend)
        trend = "downtrend" if c0['close'] < df.iloc[-5]['sma_20'] else "sideways"
        vol_conf = c0['volume'] > c1['volume']
        
        confidence = 0.5 + (0.2 if trend == "downtrend" else 0) + (0.15 if vol_conf else 0)
        
        events.append({
            "pattern_name": "Bullish Engulfing",
            "direction": "bullish",
            "candle_count": 2,
            "confidence": min(confidence, 1.0),
            "volume_confirmed": vol_conf,
            "prior_trend": trend
        })

    return events
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/patterns/US_EQ_AAPL`

**Response Payload (JSON):**
```json
{
  "symbol": "US_EQ_AAPL",
  "timestamp": "2026-05-12T16:00:00Z",
  "active_patterns": [
    {
      "pattern_name": "Hammer",
      "pattern_type": "candlestick",
      "direction": "bullish",
      "confidence": 0.85,
      "prior_trend": "downtrend",
      "volume_confirmed": true,
      "status": "confirmed"
    }
  ]
}
```

---

#### UI / UX Design Specifications

##### Chart Annotations (`#dashboardView`)

Candlestick patterns are discrete point-in-time events and are rendered directly on the chart axes.

##### Design Tokens

| Element | Style |
|---|---|
| **Bullish Icon** | Arrow Up (`▲`), Color: `--bullish-green` |
| **Bearish Icon** | Arrow Down (`▼`), Color: `--bearish-red` |
| **Placement** | 10px below Low (Bullish) or 10px above High (Bearish) |

##### User Interaction Flow
1. **Rendering:** The charting library parses the `active_patterns` array and draws the `▲` icon exactly under the candle timestamp.
2. **Hover State:** Mouse over the icon changes the cursor to `help`. A custom tooltip pops up:
   * **Title:** Hammer (Bullish)
   * **Confidence:** 85% 
   * **Context:** Volume Confirmed, Downtrend.
3. **Toggle:** A toggle switch in the control bar allows hiding "Low Confidence (<70%)" patterns to declutter the screen.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **TA-Lib Integration:** Writing native python for 24 candlestick patterns is prone to edge-case bugs. **Improvement:** Wrap the C-based `TA-Lib` library (e.g., `talib.CDLENGULFING`) for the core geometry detection, while keeping the custom Python logic purely for the context scoring (trend/volume validation).
2. **Lookahead Bias Protection:** Ensure the engine strictly only evaluates `df.iloc[:-1]` if the current daily bar has not yet closed, to prevent "forming" patterns from flickering.

##### UI/UX Roadmap

1. **Pattern Replay Mode:** Add a button that automatically scrolls the chart back in time to highlight historically successful vs. failed instances of a specific pattern (e.g., "Show me the last 5 Bullish Engulfings on this chart").

---

### Feature 11: Chart Pattern Recognition Engine (Deep Specification)

#### Overview

The Chart Pattern Recognition Engine detects **geometric structural patterns** in price data using swing point analysis, trendline regression, and volume confirmation. It covers 12 MVP patterns and 12 advanced patterns, tracking each through a full lifecycle from `detected` → `forming` → `confirmed` → `invalidated` / `expired`. The engine uses ATR-adjusted tolerances, neckline detection, and breakout/breakdown confirmation with minimum volume thresholds.

---

#### Architecture & Data Flow

```mermaid
graph TD
    OHLCV[(ohlcv_bars)] --> SWING[Swing Pivot Detector]
    SWING --> DOUBLE[Double Reversal Detector]
    SWING --> CONT[Continuation Pattern Detector]
    SWING --> ADV[Advanced Pattern Detector]

    DOUBLE --> |Double Top/Bottom| PE[(pattern_events)]
    CONT --> |Flags, Triangles| PE
    ADV --> |H&S, Wedges, Pennants| PE

    PE --> CHART[Chart Pattern Overlays]
    PE --> SETUP[Setup Generator]
    PE --> ALERT[Pattern Alert Dispatcher]
```

---

#### Detailed Configuration Specifications

##### Triangle Slope Classification Logic

| Pattern | Upper Boundary Slope ($m_{high}$) | Lower Boundary Slope ($m_{low}$) |
|---|---|---|
| Symmetrical Triangle | $< -0.05$ (Falling) | $> +0.05$ (Rising) |
| Ascending Triangle | $\approx 0$ ($\|m_{high}\| \le 0.02$, Flat) | $> +0.05$ (Rising) |
| Descending Triangle| $< -0.05$ (Falling) | $\approx 0$ ($\|m_{low}\| \le 0.02$, Flat) |

##### Volume Breakout Gate

A pattern transitioning from `forming` to `confirmed` requires price to cross the boundary *and* volume to expand.
- **Rule:** `Breakout_Volume >= 1.5 * SMA(Volume, 14)`

---

#### Code-Level Implementation Details

##### Source File: `market_ai/features/advanced_patterns.py`

```python
import pandas as pd
import numpy as np
from typing import List, Dict

def detect_head_and_shoulders(df: pd.DataFrame, swings: pd.DataFrame) -> List[Dict]:
    """
    Detects Head and Shoulders using a 5-pivot sliding window.
    """
    events = []
    # Swings DataFrame contains ['index', 'type', 'price']
    highs = swings[swings['type'] == 'high'].reset_index(drop=True)
    lows = swings[swings['type'] == 'low'].reset_index(drop=True)
    
    if len(highs) < 3 or len(lows) < 2:
        return events
        
    for i in range(len(highs) - 2):
        s0, s2, s4 = highs.iloc[i], highs.iloc[i+1], highs.iloc[i+2]
        
        # Head must be highest
        if not (s2['price'] > s0['price'] and s2['price'] > s4['price']):
            continue
            
        # Shoulder symmetry (Max 3% difference)
        shoulder_diff = abs(s0['price'] - s4['price']) / max(s0['price'], s4['price'])
        if shoulder_diff > 0.03:
            continue
            
        # Find intermediate lows (Neckline)
        mask = (lows['index'] > s0['index']) & (lows['index'] < s4['index'])
        intermediate_lows = lows[mask]
        
        if len(intermediate_lows) >= 2:
            s1, s3 = intermediate_lows.iloc[0], intermediate_lows.iloc[1]
            neckline_price = (s1['price'] + s3['price']) / 2
            target_price = neckline_price - (s2['price'] - neckline_price)
            
            events.append({
                "pattern_name": "Head and Shoulders",
                "direction": "bearish",
                "confidence": 1.0 - (shoulder_diff / 0.03), # Score 0-1 based on symmetry
                "neckline_price": neckline_price,
                "target_price": target_price,
                "status": "forming"
            })
            
    return events
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/patterns/US_EQ_AAPL`

**Response Payload (JSON):**
```json
{
  "active_patterns": [
    {
      "pattern_name": "Head and Shoulders",
      "pattern_type": "chart",
      "direction": "bearish",
      "status": "forming",
      "confidence": 0.92,
      "neckline_price": 165.50,
      "target_price": 150.00,
      "formation_progress": 85,
      "detected_at": "2026-05-10T16:00:00Z"
    }
  ]
}
```

---

#### UI / UX Design Specifications

##### Pattern Overlays (`#dashboardView`)

Chart patterns require drawing complex polygons and trendlines over the price chart.

##### Design Tokens

| Element | Style |
|---|---|
| **Boundary Lines** | `stroke: rgba(255, 255, 255, 0.4); stroke-width: 1px; stroke-dasharray: 4 4` |
| **Neckline** | `stroke: #f59e0b; stroke-width: 2px` (Solid amber) |
| **Pattern Area** | `fill: rgba(59, 130, 246, 0.05)` (Faint blue shading inside the pattern) |
| **Target Line** | `stroke: #10b981; stroke-width: 1px; stroke-dasharray: 2 2` |

##### User Interaction Flow
1. **Rendering:** When a Head & Shoulders is detected, the charting library draws a faint polygon connecting the 5 swing points (S0, S1, S2, S3, S4).
2. **Neckline Extrapolation:** The neckline is drawn starting from S1, passing through S3, and extending infinitely to the right.
3. **Formation Progress:** An alert badge on the sidebar indicates "H&S Forming (85%)".
4. **Confirmation:** If price closes below the extrapolated neckline with high volume, the pattern's status updates via WebSocket. The boundary lines turn solid, and the "Target Line" is drawn below.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Perceptually Important Points (PIP):** The current `detect_swing_points` uses a naive N-bar local maxima/minima window. **Improvement:** Implement the PIP algorithm or ZigZag with dynamic ATR thresholds to filter out market noise and identify structurally significant swings, improving pattern geometry scores.
2. **Dynamic Time Warping (DTW):** **Improvement:** Use DTW to compare the current price action against a library of 10,000 historically successful "perfect" Cup and Handle patterns, assigning a similarity score rather than relying purely on hardcoded rules.

##### UI/UX Roadmap

1. **Pattern Screener:** Add a dedicated "Pattern Scanner" view (`#scannerView`) that displays a grid of mini-charts (sparklines) showing all assets currently in the `forming` (70-90% complete) state across the entire market, allowing users to hunt for impending breakouts.

---

### Feature 12: Trading Setup Playbook Engine (Deep Specification)

#### Overview

The Trading Setup Playbook Engine evaluates pattern detections and indicator states against predefined **trading playbooks** to generate scored trade setups. It implements the **Anish Singh Thakur-style 8-point checklist** and **Power of Stocks-style setups**. Each setup receives a star rating (3-star, 5-star, or Super Setup) based on how many checklist criteria are satisfied. Setups that fail minimum criteria are automatically rejected.

---

#### Architecture & Data Flow

```mermaid
graph TD
    PATTERNS[(pattern_events)] --> ENGINE[Setup Engine]
    INDICATORS[(technical_indicators)] --> ENGINE
    SR[Support/Resistance Levels] --> ENGINE
    ENGINE --> CHECKLIST[8-Point Checklist Evaluator]
    CHECKLIST --> SCORE{Star Rating}
    SCORE -->|0-2 points| REJECT[❌ Rejected]
    SCORE -->|3-4 points| WATCH[⭐⭐⭐ Watchlist Only]
    SCORE -->|5-7 points| VALID[⭐⭐⭐⭐⭐ Valid Candidate]
    SCORE -->|8 points| SUPER[🌟 Super Setup]
    VALID --> DB[(trading_setups)]
    SUPER --> DB
    WATCH --> DB
```

---

#### Detailed Configuration Specifications

##### The 8-Point Checklist Evaluator

| # | Checklist Item | Evaluation Logic | Score |
|---|---|---|---|
| 1 | **Trend Alignment** | Is setup direction == higher timeframe `adx_trend_direction`? | +1 |
| 2 | **Market Structure** | Is `close` above most recent Swing High (Bullish) or below Swing Low (Bearish)? | +1 |
| 3 | **200 EMA Check** | Is `close > ema_200` (Long) or `close < ema_200` (Short)? | +1 |
| 4 | **S/R Proximity** | Is `abs(close - nearest_support)` < 1%? | +1 |
| 5 | **Momentum Conf.** | Long: `rsi_14 > 50` AND `macd_hist > 0`. Short: `rsi_14 < 50` AND `macd_hist < 0`. | +1 |
| 6 | **Entry Candle** | Is the trigger candle a confirmed reversal pattern (e.g., Hammer/Engulfing)? | +1 |
| 7 | **Risk-Reward** | Is calculated `RRR >= 1.5`? | +1 |
| 8 | **Volume Expansion** | Is `volume > 1.5 * vol_sma_20` on the trigger candle? | +1 |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/strategies/setup_engine.py`

```python
from typing import Dict, Any

class SetupEvaluator:
    def __init__(self, db_session):
        self.db = db_session

    def evaluate_checklist(self, symbol: str, direction: str, current_features: Dict[str, Any]) -> Dict[str, Any]:
        """Runs the 8-point checklist and assigns a star rating."""
        scores = {
            "trend": 1 if current_features.get('htf_trend') == direction else 0,
            "ema_200": 1 if (direction == 'long' and current_features['close'] > current_features['ema_200']) or \
                            (direction == 'short' and current_features['close'] < current_features['ema_200']) else 0,
            "momentum": 1 if (direction == 'long' and current_features['rsi_14'] > 50) or \
                             (direction == 'short' and current_features['rsi_14'] < 50) else 0,
            "volume": 1 if current_features['volume_expansion'] else 0,
            # ... other 4 checks
        }
        
        # Hardcoded for example, typically these are calculated
        scores['structure'] = 1
        scores['sr_proximity'] = 1
        scores['candle'] = 1
        scores['rrr'] = 1
        
        total_score = sum(scores.values())
        
        rating = "Rejected"
        if total_score >= 8: rating = "Super Setup"
        elif total_score >= 5: rating = "5-Star"
        elif total_score >= 3: rating = "3-Star"
        
        return {
            "total_score": total_score,
            "star_rating": rating,
            "breakdown": scores,
            "is_valid": total_score >= 5 # Only 5-star and above are valid candidates
        }
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/setups/active`

**Response Payload (JSON):**
```json
{
  "symbol": "IN_EQ_TCS",
  "setup_name": "Bullish Engulfing at Support",
  "direction": "long",
  "star_rating": "5-Star",
  "checklist_score": 6,
  "checklist_breakdown": {
    "trend": 1, "structure": 1, "ema_200": 0, "sr_proximity": 1,
    "momentum": 1, "candle": 1, "rrr": 1, "volume": 0
  },
  "entry_price": 3850.00,
  "stop_loss": 3790.00,
  "target": 3980.00,
  "risk_reward_ratio": 2.16
}
```

---

#### UI / UX Design Specifications

##### Setup Card Component (`#alertsView`)

The Setup Card is the primary interface for the user to review and approve trades.

##### Design Tokens

| Star Rating | Primary Color | Background Gradient |
|---|---|---|
| **Super Setup** | `#8b5cf6` (Purple) | `linear-gradient(135deg, rgba(139, 92, 246, 0.2), rgba(0,0,0,0))` |
| **5-Star** | `#f59e0b` (Amber) | `linear-gradient(135deg, rgba(245, 158, 11, 0.2), rgba(0,0,0,0))` |
| **3-Star** | `#64748b` (Slate) | `linear-gradient(135deg, rgba(100, 116, 139, 0.2), rgba(0,0,0,0))` |

##### User Interaction Flow
1. **Card Layout:** Header contains Symbol and Setup Name. A prominent badge shows `★★★★★ (6/8)`.
2. **Checklist Expansion:** Clicking the badge expands an accordion detailing exactly which of the 8 checks passed (green checkmark `✓`) and failed (gray cross `✗`).
3. **Action Buttons:** At the bottom, two buttons: `[ Reject ]` (ghost button) and `[ Execute Paper Trade ]` (solid accent button).
4. **Post-Action:** Clicking Execute fires the API, displays a success toast, and fades the card out of the "Active Setups" view into the "Paper Trades" view.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Hardcoded Playbooks:** Currently, setups are hardcoded Python classes. **Improvement:** Implement a DSL (Domain Specific Language) or a visual Node-editor in the UI to allow users to create custom playbooks (e.g., "If RSI < 30 AND Close > SMA200 -> Create Setup") and save them to the database without deploying new code.

##### UI/UX Roadmap

1. **Checklist Override:** Sometimes a 4/8 setup is visually perfect to a human. **Improvement:** Add a "Force Promote" button allowing admins to manually override a rejected setup, logging the manual override in the audit trail.

---

### Feature 13: Risk-Reward Calculation Engine (Deep Specification)

#### Overview

The Risk-Reward Engine validates every trade setup by calculating entry, stop loss, targets, risk-reward ratio, and position sizing. It enforces minimum RRR thresholds per strategy family and provides capital sizing simulations. No setup can proceed to signal generation without passing risk-reward validation.

---

#### Architecture & Data Flow

```mermaid
graph LR
    SETUP[(trading_setups)] --> RR[Risk-Reward Calculator]
    RR --> VALIDATE{RRR ≥ Threshold?}
    VALIDATE -->|Yes| PASS[Setup Validated]
    VALIDATE -->|No| REJECT[Setup Rejected]
    PASS --> SIZING[Position Sizing Simulator]
    SIZING --> COST[Virtual Cost Model]
    COST --> SIGNAL[Signal Engine]
```

---

#### Detailed Configuration Specifications

##### Risk Rules & Constraints

| Rule | Parameter | Purpose |
|---|---|---|
| `MAX_ACCOUNT_RISK_PCT` | `0.01` (1%) | Caps maximum theoretical loss per trade relative to total capital. |
| `MIN_RRR_DEFAULT` | `1.5` | Baseline RRR required for any checklist setup. |
| `MIN_RRR_EMA5` | `3.0` | 5 EMA strategy has a low win rate, so it requires high RRR to be profitable. |
| `ATR_SL_MULTIPLIER` | `1.2` | Stop losses are placed 1.2x ATR below support to prevent hunting. |

##### Transaction Cost Model (India Equity Example)

| Fee Type | Rate | Description |
|---|---|---|
| Brokerage | ₹20 or 0.05% | Standard discount broker fee (whichever is lower). |
| STT | 0.1% | Securities Transaction Tax (Delivery). |
| Exchange TXN | 0.00345% | NSE transaction charge. |
| GST | 18% | On brokerage + exchange fees. |
| Slippage | 0.05% | Assumed execution variance against the quote. |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/risk/risk_manager.py`

```python
import math
from typing import Dict

class RiskManager:
    def __init__(self, account_capital: float = 100000.0, risk_pct: float = 0.01):
        self.capital = account_capital
        self.risk_pct = risk_pct
        self.max_risk_amount = self.capital * self.risk_pct

    def calculate_position_size(self, entry: float, stop_loss: float) -> Dict[str, float]:
        """
        Calculates position size based on fixed fractional risk.
        """
        risk_per_share = abs(entry - stop_loss)
        if risk_per_share <= 0:
            raise ValueError("Stop loss cannot equal or exceed entry price in trade direction.")
            
        # Max shares we can buy without risking more than 1% of capital
        theoretical_shares = self.max_risk_amount / risk_per_share
        
        # Must be whole numbers for equities
        actual_shares = math.floor(theoretical_shares)
        
        # Re-calculate actual risk based on whole shares
        actual_risk = actual_shares * risk_per_share
        margin_required = actual_shares * entry
        
        if margin_required > self.capital:
            # Fallback: Can't afford the 1% risk position size, cap at max capital
            actual_shares = math.floor(self.capital / entry)
            actual_risk = actual_shares * risk_per_share
            margin_required = actual_shares * entry

        return {
            "quantity": actual_shares,
            "risk_amount": actual_risk,
            "margin_required": margin_required,
            "risk_per_share": risk_per_share
        }
```

---

#### API & Data Contracts

##### Request: `POST /api/v1/risk/simulate`

**Payload:**
```json
{
  "entry_price": 150.0,
  "stop_loss": 145.0,
  "target": 165.0,
  "capital": 50000.0
}
```

**Response (JSON):**
```json
{
  "risk_reward_ratio": 3.0,
  "position_size": 100,
  "max_loss": 500.0,
  "max_profit": 1500.0,
  "margin_required": 15000.0,
  "costs": {
    "brokerage": 20.0,
    "slippage_est": 7.5,
    "net_profit": 1472.5
  }
}
```

---

#### UI / UX Design Specifications

##### Risk Profile Simulator (`#alertsView` -> Setup Modal)

Before executing a trade, the user views a simulated risk profile.

##### Design Tokens

| Element | Style |
|---|---|
| **Risk Amount Text** | `color: #ef4444; font-weight: 700; font-family: 'JetBrains Mono', monospace` |
| **Profit Amount Text**| `color: #10b981; font-weight: 700; font-family: 'JetBrains Mono', monospace` |
| **Progress Bar** | Split bar: Left side red (risk size), right side green (reward size). Flex-basis proportional to RRR. |

##### User Interaction Flow
1. **Slider Input:** The modal includes a slider labeled "Risk Tolerance" (0.5% to 2.0%, default 1.0%).
2. **Real-time Recalculation:** As the user drags the slider, the `quantity`, `margin_required`, and `max_loss` numbers update instantaneously via a lightweight JS function (no API call needed).
3. **Constraint Warning:** If the slider pushes `margin_required` past available capital, the text turns orange and a tooltip appears: "Exceeds available buying power. Quantity capped."

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Static Slippage:** Slippage is currently hardcoded at 0.05%. **Improvement:** Dynamically calculate slippage based on the asset's Average True Range (ATR) and recent order book liquidity (if tick data is available).
2. **Margin Isolation:** Currently assumes cash trading (1x leverage). **Improvement:** Add configurable margin multipliers per asset class (e.g., 5x for Intraday India Equities, 10x for Crypto Futures) to accurately simulate leveraged position sizing.

##### UI/UX Roadmap

1. **Portfolio Heatmap:** Add a risk heatmap showing correlated exposure. E.g., if you have 5 open trades all risking 1% on Tech stocks, the heatmap warns that a sector-wide crash could result in a 5% portfolio drawdown.

---

### Feature 14: Backtesting & Walk-Forward Engine (Deep Specification)

#### Overview

The Backtesting Engine validates trading setups against historical data using **walk-forward validation**, **realistic cost models**, and **comprehensive bias controls**. It prevents look-ahead bias, survivorship bias, and parameter overfitting. Only setups that pass backtesting with acceptable metrics can be promoted to active use through a **human review approval workflow**.

---

#### Architecture & Data Flow

```mermaid
graph TD
    SETUP[(trading_setups)] --> BT[Backtest Engine]
    OHLCV[(ohlcv_bars - adjusted)] --> BT
    BT --> WF[Walk-Forward Splitter]
    WF --> SIM[Trade Simulator]
    SIM --> COST[Cost Model]
    COST --> METRICS[Performance Metrics]
    METRICS --> PROMO{Promotion Gate}
    PROMO -->|Passes + Human Approval| ACTIVE[Setup Promoted]
    PROMO -->|Fails| REJECT[Setup Rejected]
    METRICS --> DB[(backtest_runs / backtest_trades)]
```

---

#### Detailed Configuration Specifications

##### Walk-Forward Validation Setup

Walk-forward validation prevents curve-fitting by training on past data and testing on unseen future data, rolling forward over time.

| Parameter | Value | Description |
|---|---|---|
| `train_window` | 12 months | In-sample optimization period |
| `test_window` | 3 months | Out-of-sample validation period |
| `step_size` | 3 months | How far the window rolls forward |
| `total_folds` | 5+ | Number of out-of-sample segments |

##### Strict Promotion Criteria

A setup automatically fails backtest validation if it misses any of these thresholds on the **Out-of-Sample (Test)** data:

1. `win_rate >= 0.45` (45%)
2. `profit_factor >= 1.5`
3. `max_drawdown <= 0.15` (15%)
4. `num_trades >= 30` (Statistical significance requirement)

---

#### Code-Level Implementation Details

##### Source File: `market_ai/backtesting/simulator.py`

The simulator relies on vectorized pandas logic where possible, falling back to numba-compiled loops for path-dependent logic (like trailing stops).

```python
import pandas as pd
import numpy as np

class TradeSimulator:
    def __init__(self, df: pd.DataFrame):
        # df must contain point-in-time features, entry_signals, and exit_signals
        self.df = df
        
    def simulate(self) -> pd.DataFrame:
        """Simulates trades and returns an equity curve."""
        # Shift signals by 1 to prevent lookahead bias (trade executes on NEXT open)
        self.df['execute_long'] = self.df['signal_long'].shift(1)
        self.df['execute_exit'] = self.df['signal_exit'].shift(1)
        
        in_position = False
        entry_price = 0.0
        equity = 100000.0
        equity_curve = []
        
        for index, row in self.df.iterrows():
            if not in_position and row['execute_long']:
                in_position = True
                entry_price = row['open'] # Execution at open
                
            elif in_position and row['execute_exit']:
                in_position = False
                exit_price = row['open']
                
                # Calculate return
                trade_return = (exit_price - entry_price) / entry_price
                equity = equity * (1 + trade_return)
                
            equity_curve.append(equity)
            
        self.df['equity'] = equity_curve
        return self.df
```

---

#### API & Data Contracts

##### Request: `POST /api/v1/backtest/run`

**Payload:**
```json
{
  "setup_id": "setup_bullish_engulfing",
  "symbol_universe": ["US_EQ_AAPL", "US_EQ_MSFT"],
  "start_date": "2020-01-01",
  "end_date": "2026-01-01",
  "initial_capital": 100000,
  "transaction_costs": {"brokerage": 0.0005, "slippage": 0.0005}
}
```

**Response (JSON):**
```json
{
  "run_id": 984,
  "status": "completed",
  "metrics": {
    "total_trades": 142,
    "win_rate": 0.52,
    "profit_factor": 1.84,
    "max_drawdown": 0.08,
    "sharpe_ratio": 1.2
  },
  "passed_promotion_gate": true
}
```

---

#### UI / UX Design Specifications

##### Backtest Lab Dashboard (`#backtestLabView`)

The Lab is a complex view for reviewing simulated equity curves.

##### Design Tokens

| Element | Style |
|---|---|
| **Equity Curve Line** | `stroke: #3b82f6` (Blue), area below filled with `linear-gradient` |
| **Drawdown Underwater Chart** | `fill: rgba(239, 68, 68, 0.3)` (Red shading for drawdowns) |
| **Pass/Fail Badge** | Large, prominent stamp. Pass: Green outline. Fail: Red outline. |

##### User Interaction Flow
1. **Execution:** User clicks "Run Backtest". A progress bar appears (backtests can take 10-30 seconds).
2. **Result Rendering:** The UI renders an interactive ApexChart or LightweightCharts instance showing the Equity Curve overlaid on the Benchmark (e.g., S&P 500 Buy & Hold in gray).
3. **Drawdown Analysis:** Below the main chart is an "Underwater Chart" that shows depth and duration of drawdowns.
4. **Governance Action:** If `passed_promotion_gate == true`, a button unlocks for Admins: `[ Promote Setup to Live ]`. Clicking it records the admin's ID and enables the setup for live Signal Generation.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Python Loop Performance:** Iterating through rows (`iterrows`) in `TradeSimulator` is extremely slow in Python. **Improvement:** Rewrite the core simulation loop in Cython, or use `numba.njit` to compile the loop to machine code, reducing simulation time from 15 seconds to 50 milliseconds.
2. **Intraday Memory Limits:** Backtesting 5-minute candles over 5 years across 35 assets requires ~10GB of RAM. **Improvement:** Implement chunked backtesting, calculating metrics on smaller time windows and aggregating the results, avoiding loading the entire dataset into memory at once.

##### UI/UX Roadmap

1. **Trade Scatter Plot:** Add a scatter plot showing Trade Duration (X-axis) vs Profit/Loss (Y-axis). This visually reveals if winning trades take longer to play out than losing trades, highlighting optimal time-based exit strategies.

---

### Feature 15: News & Event Processing Engine (Deep Specification)

#### Overview

The News & Event Processing Engine fetches, deduplicates, classifies, and maps news events to asset symbols. It enforces strict **SSRF protection** on all HTTP requests, respects **content rights policies** (storing only metadata unless licensed), and uses a **4-tier source reliability system**. News events are displayed as chart markers and can confirm or contradict technical setups.

---

#### Architecture & Data Flow

```mermaid
graph TD
    RSS[RSS Feed URLs] -->|SSRF Guard| FETCH[Secure Fetch]
    FETCH --> DEDUP[MD5 Deduplicator]
    DEDUP --> MAP[Symbol Mapper]
    MAP --> CLASSIFY[Event Classifier]
    CLASSIFY --> SENTIMENT[Sentiment Classifier]
    SENTIMENT --> DB[(news_events)]
    DB --> CHART[Chart Markers]
    DB --> SETUP[Setup Event Risk]
    DB --> SIGNAL[Signal Evidence]
```

---

#### Detailed Configuration Specifications

##### Source Tiers and Signal Weighting

| Tier | Example Sources | Signal Score Weighting | Use Case |
|---|---|---|---|
| **Tier 1** | SEC Filings, NSE/BSE Corporate Announcements | 100% | High-conviction fundamental triggers |
| **Tier 2** | Bloomberg, Reuters, WSJ | 80% | Context and macro sentiment |
| **Tier 3** | Yahoo Finance, Moneycontrol | 50% | General awareness |
| **Tier 4** | Twitter/X, Reddit, Unofficial Blogs | **0% (Disabled)** | Sentiment only; blocked from generating trades |

##### Content Rights Policy Enforcement

To ensure copyright compliance, the database schema enforces what text is stored based on the source's license.

| Policy | `headline` | `summary` | `full_text` |
|---|:---:|:---:|:---:|
| `licensed` | ✅ | ✅ | ✅ |
| `rss_allowed` | ✅ | ✅ | ❌ |
| `metadata_only` | ✅ | ❌ | ❌ |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/news/processor.py` (SSRF Guard)

Fetching untrusted URLs requires strict Server-Side Request Forgery protection to prevent the app from scanning the internal Docker network or cloud metadata services.

```python
import socket
import urllib.parse
import requests
from typing import Optional

class SSRFGuard:
    def __init__(self, allowlist_domains: list[str]):
        self.allowlist = allowlist_domains
        self.blocked_ips = [
            "127.", "10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.2", "172.3", "192.168.", "169.254."
        ]

    def _is_ip_blocked(self, ip: str) -> bool:
        """Checks if IP is localhost, private, or AWS metadata."""
        return any(ip.startswith(prefix) for prefix in self.blocked_ips)

    def secure_fetch(self, url: str) -> Optional[str]:
        """Safely fetches a URL after DNS resolution and IP validation."""
        parsed = urllib.parse.urlparse(url)
        
        if parsed.hostname not in self.allowlist:
            raise ValueError(f"Domain {parsed.hostname} not in allowlist.")
            
        try:
            # Resolve IP to prevent DNS rebinding attacks
            ip = socket.gethostbyname(parsed.hostname)
        except socket.gaierror:
            return None
            
        if self._is_ip_blocked(ip):
            raise PermissionError(f"Attempted to access restricted IP: {ip}")
            
        # Perform fetch with strict timeout and no redirects
        try:
            response = requests.get(url, timeout=5, allow_redirects=False)
            response.raise_for_status()
            return response.text
        except requests.RequestException:
            return None
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/news/US_EQ_AAPL`

**Response Payload (JSON):**
```json
{
  "symbol": "US_EQ_AAPL",
  "events": [
    {
      "id": 1042,
      "headline": "Apple announces $110B stock buyback, beats Q2 estimates",
      "source_url": "https://finance.yahoo.com/news/...",
      "source_tier": 3,
      "event_type": "earnings",
      "sentiment": "positive",
      "published_at": "2026-05-02T20:30:00Z"
    }
  ]
}
```

---

#### UI / UX Design Specifications

##### News Feed & Chart Integration

News acts as both a readable feed and visual context on the chart.

##### Design Tokens

| Event Type | Marker Style (Chart) | Tag Style (Feed) |
|---|---|---|
| `earnings` | Gold Circle (`#eab308`) with 'E' | Outline tag, Gold border |
| `dividend` | Purple Circle (`#a855f7`) with 'D' | Outline tag, Purple border |
| `regulatory`| Red Square (`#ef4444`) with '!' | Solid tag, Red background |

##### User Interaction Flow
1. **Sidebar Feed:** A scrolling list of news headlines lives in a sidebar next to the chart.
2. **Chart Sync:** Clicking a headline in the sidebar automatically pans the chart to the exact candlestick where that news was published, highlighting the candle.
3. **Marker Click:** Conversely, clicking an 'E' (Earnings) marker directly on the chart opens a modal containing the headline, summary, and a button linking to the original `source_url`.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Deduplication Logic:** Currently, deduplication uses an exact MD5 hash of `title + url`. **Improvement:** Implement SimHash or MinHash to detect semantically similar headlines across different news sources (e.g., Reuters and Bloomberg reporting the exact same event with slightly different wording) to prevent flooding the timeline with duplicate events.
2. **Websocket Streaming:** News currently updates on page load or manual refresh. **Improvement:** Push new headlines to the frontend via WebSockets in real-time as the Celery beat tasks process them.

##### UI/UX Roadmap

1. **Impact Heatmap:** Add a visual indicator next to headlines showing the historical average price impact of similar events. (e.g., Next to an 'Earnings Beat' headline, display `Avg Impact: +4.2% over 3 days`).

---

### Feature 16: LLM Sentiment & Impact Classifier (Deep Specification)

#### Overview

The LLM Sentiment & Impact Classifier analyzes news headlines using a **dual-path classification system**: a fast **rule-based regex dictionary** for common patterns, with fallback to an **Ollama LLM (LLaMA3)** for complex or ambiguous headlines. The classifier outputs sentiment (`positive`, `negative`, `neutral`), event type, confidence score, impact level, and risk tags — all within a schema-constrained output format to mitigate prompt injection attacks.

---

#### Architecture & Data Flow

```mermaid
graph TD
    HEADLINE[News Headline] --> RULES{Rule-Based Classifier}
    RULES -->|Match found| OUTPUT[Structured Classification]
    RULES -->|No match| LLM[Ollama LLaMA3 API]
    LLM --> SCHEMA[Schema-Constrained Output]
    SCHEMA --> OUTPUT
    OUTPUT --> DB[(news_events)]
    
    subgraph Local LLM Context
        LLM
        SCHEMA
    end
```

---

#### Detailed Configuration Specifications

##### Classification Taxonomies

**Event Types (`event_type`):**
- `earnings`: Quarterly/Annual results, revenue guidance
- `corporate`: Executive changes, M&A, splits, spin-offs
- `regulatory`: SEC probes, FDA approvals, rate hikes
- `macro`: Inflation, employment, geopolitical
- `other`: General PR, product announcements

**Impact Levels (`impact_level`):**
- `high`: Expected to move price > 3% (e.g., Surprise Earnings, M&A)
- `medium`: Expected to move price 1-3% (e.g., Executive resignation)
- `low`: Minimal expected price impact (e.g., Minor product update)

##### FinBERT Keyword Scoring

For rule-based scoring, we utilize a local mapping inspired by FinBERT weights:
| Keyword | Sentiment | Base Impact |
|---|---|---|
| `beat(s) estimates` | Positive | 0.8 |
| `misses estimates` | Negative | 0.8 |
| `files for bankruptcy` | Negative | 1.0 |
| `announces dividend` | Positive | 0.6 |
| `investigation into` | Negative | 0.7 |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/news/classifier.py`

```python
import json
import re
import requests
from typing import Dict, Any

class NewsClassifier:
    def __init__(self, ollama_url: str = "http://localhost:11434/api/generate"):
        self.ollama_url = ollama_url
        # Pre-compile fast regex rules
        self.rules_positive = re.compile(r'\b(beat|soar|surge|jump|record high|upgrade)\b', re.IGNORECASE)
        self.rules_negative = re.compile(r'\b(miss|plunge|crash|downgrade|lawsuit|probe)\b', re.IGNORECASE)

    def classify(self, headline: str) -> Dict[str, Any]:
        """Dual-path classification."""
        # Path 1: Fast Rule-Based Match (Sub-millisecond)
        if self.rules_positive.search(headline):
            return self._build_response("positive", "other", 0.8, "medium")
        if self.rules_negative.search(headline):
            return self._build_response("negative", "other", 0.8, "medium")

        # Path 2: LLM Fallback (200ms - 2s)
        prompt = f"""
        Analyze this financial headline. Output strictly valid JSON. Do not include markdown blocks.
        Headline: "{headline}"
        
        Required JSON Schema:
        {{
            "sentiment": "positive|negative|neutral",
            "event_type": "earnings|corporate|regulatory|macro|other",
            "confidence": 0.0 to 1.0,
            "impact_level": "high|medium|low"
        }}
        """
        try:
            resp = requests.post(self.ollama_url, json={
                "model": "llama3",
                "prompt": prompt,
                "stream": False,
                "format": "json" # Forces Ollama to output valid JSON
            }, timeout=5.0)
            
            data = resp.json()
            # Parse and validate the JSON string returned by the LLM
            llm_result = json.loads(data['response'])
            
            # Additional validation to prevent hallucinated keys
            return self._build_response(
                sentiment=llm_result.get('sentiment', 'neutral'),
                event_type=llm_result.get('event_type', 'other'),
                confidence=float(llm_result.get('confidence', 0.5)),
                impact_level=llm_result.get('impact_level', 'low')
            )
        except Exception as e:
            # Fallback if LLM is down or hallucinates bad JSON
            return self._build_response("neutral", "other", 0.1, "low")
            
    def _build_response(self, sentiment, event, conf, impact) -> dict:
        return {"sentiment": sentiment, "event_type": event, "confidence": conf, "impact_level": impact}
```

---

#### API & Data Contracts

##### Request: `POST /api/v1/news/classify/test` (Admin Only)

**Payload:**
```json
{
  "headline": "Tesla SEC investigation expands to Autopilot safety claims"
}
```

**Response (JSON):**
```json
{
  "classification": {
    "sentiment": "negative",
    "event_type": "regulatory",
    "confidence": 0.95,
    "impact_level": "high"
  },
  "processing_path": "llm",
  "latency_ms": 452
}
```

---

#### UI / UX Design Specifications

##### Sentiment Breakdown Module (`#registryView` -> Asset Detail)

Shows the aggregate sentiment for an asset over the last 7 days.

##### Design Tokens

| Element | Style |
|---|---|
| **Sentiment Meter** | Semi-circle SVG. Needle points left (red), center (slate), or right (green). |
| **Keyword Bubbles**| `border-radius: 9999px; font-size: 0.8rem; padding: 4px 12px;` |

##### User Interaction Flow
1. **Visual Gauge:** A speedometer-style gauge shows the aggregate sentiment score (e.g., 75% Bullish).
2. **Top Keywords:** Below the gauge, the top 5 keywords driving the sentiment are displayed as floating bubbles.
   - Example: `[Beat Estimates +0.8]` (Green Bubble)
   - Example: `[CEO Resigns -0.9]` (Red Bubble)
3. **Hover Context:** Hovering over a keyword bubble displays a tooltip listing the actual headlines that contained that phrase.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Local LLM VRAM Limits:** Running LLaMA3 locally requires ~6-8GB of VRAM. **Improvement:** If deploying on CPU-only infrastructure, replace Ollama/LLaMA3 with a quantized, task-specific distilled model like `distilroberta-finetuned-financial-news-sentiment-analysis` running via ONNX Runtime, achieving 10ms inference on CPU.
2. **Entity Resolution:** The LLM might misattribute sentiment if multiple companies are in one headline (e.g., "Apple crushes earnings while Microsoft stumbles"). **Improvement:** Implement strict Named Entity Recognition (NER) masking before classification.

##### UI/UX Roadmap

1. **LLM Rationale Overlay:** Allow users to click a "Why?" button next to a sentiment tag to view the raw reasoning trace generated by the LLM (e.g., `"The model classified this as 'high' impact because 'SEC investigation' historically correlates with >5% volatility."`).

---

### Feature 17: Signal Score Fusion Engine (Deep Specification)

#### Overview

The Signal Score Fusion Engine combines **technical indicators**, **news sentiment**, and **backtest evidence** into a single composite score using a weighted average formula. The weights are: **Technical 70%**, **Sentiment 20%**, **Backtest 10%**. The engine also applies event-risk penalties and data-quality penalties to downgrade scores when conditions warrant caution.

---

#### Architecture & Data Flow

```mermaid
graph LR
    TECH[Technical Score 0-1] -->|70%| FUSION[Fusion Engine]
    SENT[Sentiment Score 0-1] -->|20%| FUSION
    BT[Backtest Score 0-1] -->|10%| FUSION
    FUSION --> PENALTY{Penalty Checks}
    PENALTY -->|Event Risk| ADJ[Adjusted Score]
    PENALTY -->|Data Quality| ADJ
    ADJ --> COMPOSITE[Composite Signal Score]
```

---

#### Detailed Configuration Specifications

##### Fusion Weight Matrix

| Component | Default Weight | Range | Definition |
|---|---|---|---|
| Technical | `0.70` | 0.0 - 1.0 | Setup checklist score + pattern confidence + volume expansion |
| Sentiment | `0.20` | -1.0 - 1.0 | Alignment of recent news with the trade direction |
| Backtest | `0.10` | 0.0 - 1.0 | Historical win rate of the setup |

##### Penalty Logic

Penalties are multiplicative, applied after the base fusion score is calculated.

| Penalty Type | Condition | Multiplier |
|---|---|---|
| `Data Warning` | Data Quality == `warning` | `* 0.90` (10% reduction) |
| `Event Risk` | High impact earnings/macro event < 48hrs | `* 0.75` (25% reduction) |
| `Low Liquidity` | Volume SMA20 < Strategy Minimum | `* 0.50` (50% reduction) |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/signals/score_engine.py`

```python
import math

class SignalScoreEngine:
    def __init__(self):
        self.weights = {
            "technical": 0.70,
            "sentiment": 0.20,
            "backtest": 0.10
        }

    def compute_fusion_score(
        self, 
        tech_score: float, 
        sentiment_score: float, 
        backtest_score: float, 
        penalties: list[str]
    ) -> float:
        """
        Computes the weighted composite score and applies penalties.
        All input scores must be normalized between 0.0 and 1.0.
        """
        # Base Weighted Average
        base_score = (
            (tech_score * self.weights['technical']) +
            (sentiment_score * self.weights['sentiment']) +
            (backtest_score * self.weights['backtest'])
        )
        
        # Multiplicative Penalties
        multiplier = 1.0
        if "data_warning" in penalties:
            multiplier *= 0.90
        if "event_risk" in penalties:
            multiplier *= 0.75
        if "rumor_source" in penalties:
            multiplier *= 0.50 # Severe penalty for Tier 4 news

        final_score = base_score * multiplier
        
        # Clamp between 0.0 and 1.0 to prevent mathematical artifacts
        return max(0.0, min(1.0, final_score))
        
    def normalize_sentiment(self, direction: str, sentiment: str, conf: float) -> float:
        """
        Aligns sentiment with trade direction.
        If long and news is positive -> Score 1.0
        If long and news is negative -> Score 0.0
        """
        if sentiment == "neutral": return 0.5
        
        is_aligned = (direction == "long" and sentiment == "positive") or \
                     (direction == "short" and sentiment == "negative")
                     
        # If aligned, score goes 0.5 -> 1.0 based on confidence. If opposed, 0.5 -> 0.0
        if is_aligned:
            return 0.5 + (0.5 * conf)
        else:
            return 0.5 - (0.5 * conf)
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/audit/signals/1234/fusion-details`

**Response Payload (JSON):**
```json
{
  "signal_id": 1234,
  "base_scores": {
    "technical": 0.85,
    "sentiment": 0.90,
    "backtest": 0.65
  },
  "weights": {"technical": 0.7, "sentiment": 0.2, "backtest": 0.1},
  "raw_composite": 0.84,
  "penalties_applied": ["data_warning"],
  "final_fusion_score": 0.756
}
```

---

#### UI / UX Design Specifications

##### Fusion Breakdown Radar Chart (`#alertsView` -> Signal Detail)

A visual representation of how the final score was derived helps users trust the system.

##### Design Tokens

| Element | Style |
|---|---|
| **Radar Polygon** | `fill: rgba(59, 130, 246, 0.4); stroke: #3b82f6` |
| **Penalty Alert Text** | `color: #f59e0b; font-size: 0.85rem` |

##### User Interaction Flow
1. **Visual Breakdown:** The UI renders a small 3-axis Radar Chart (Technical, Sentiment, Backtest).
2. **Polygon Shape:** A perfectly balanced, high-confidence signal draws a large triangle. If the signal is purely technical but news is bad, the shape skews heavily toward the Technical axis.
3. **Penalty Notification:** If `penalties_applied` is not empty, a yellow warning banner appears below the radar chart: `"Score reduced by 10% due to active Data Quality warning on this asset."`

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Static Weights:** Currently, 70/20/10 weights are hardcoded. **Improvement:** Implement Dynamic Weighting using a meta-ML model. If the VIX (volatility index) spikes > 30, the system automatically increases the Technical weight to 90% and ignores Backtest weight, as historical backtests are less reliable during black swan crashes.

##### UI/UX Roadmap

1. **Score Sensitivity Sliders:** Add an interactive "What-If" slider panel allowing the user to temporarily change the 70/20/10 weights in the UI to see how the signal score would change if they personally favored Fundamentals over Technicals.

---

### Feature 18: Explainable Signal Builder (Deep Specification)

#### Overview

The Explainable Signal Builder generates **fully transparent research signals** where every signal includes a complete evidence trail explaining why it was generated. Signals include trigger reason, trend evidence, indicator evidence, pattern evidence, setup evidence, news evidence, backtest evidence, entry/SL/targets, confidence score, and data quality state. A signal is generated **only** when all mandatory conditions pass — otherwise it is rejected with a specific reason.

---

#### Architecture & Data Flow

```mermaid
graph TD
    FUSION[Composite Score] --> BUILDER[Signal Builder]
    SETUP[(trading_setups)] --> BUILDER
    NEWS[(news_events)] --> BUILDER
    BACKTEST[(backtest_runs)] --> BUILDER
    INDICATORS[(technical_indicators)] --> BUILDER
    BUILDER --> REJECT{Rejection Rules}
    REJECT -->|9 rejection checks pass| SIGNAL[Signal Generated]
    REJECT -->|Any check fails| BLOCKED[Signal Rejected]
    SIGNAL --> DB[(signals)]
    SIGNAL --> AUDIT[(audit_logs)]
    SIGNAL --> NOTIFY[Notification Dispatcher]
```

---

#### Detailed Configuration Specifications

##### The 9 Signal Rejection Rules

This is the ultimate gatekeeper. Even if a setup has a 100% win rate in backtesting, it will be blocked here if current conditions are unsafe.

| Rule # | Rejection Condition | Log Output Example |
|---|---|---|
| 1 | `entry`, `stop_loss`, or `target` is None | `"Rejected: Incomplete trade geometry."` |
| 2 | `risk_reward_ratio < 1.0` | `"Rejected: RRR (0.8) fails minimum threshold."` |
| 3 | `data_quality == 'failed'` | `"Rejected: Data quality critical failure."` |
| 4 | News Tier == 4 AND Sentiment is Opposed | `"Rejected: Contradictory social media rumor."` |
| 5 | Setup Backtest Win Rate < 40% | `"Rejected: Historical backtest evidence too weak."` |
| 6 | Pattern status is `forming` | `"Rejected: Pattern breakout unconfirmed."` |
| 7 | `corporate_action == 'adjustment_pending'` | `"Rejected: Pending corporate action."` |
| 8 | Conflicting Active Signal exists | `"Rejected: Active SHORT signal already exists for asset."` |
| 9 | `confidence_score < 0.60` | `"Rejected: Fusion score (0.55) below confidence threshold."` |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/signals/signal_builder.py`

```python
import json
from datetime import datetime
from typing import Dict, Any, Tuple

class SignalBuilder:
    def __init__(self, db_session):
        self.db = db_session

    def _build_trigger_reason(self, setup: Dict, tech: Dict, news: Dict) -> str:
        """
        Constructs a human-readable, grammatically correct explanation using string templating.
        """
        direction_text = "Bullish" if setup['direction'] == "long" else "Bearish"
        
        reason = f"{setup['setup_name']} ({direction_text}) detected."
        
        # Append technical evidence
        if tech.get('volume_expansion'):
            reason += f" Confirmed by high volume breakout."
        if tech.get('rsi_zone') in ('oversold', 'overbought'):
            reason += f" RSI indicates {tech['rsi_zone']} conditions ({tech['rsi_14']:.1f})."
            
        # Append news evidence
        if news.get('headline'):
            reason += f" Supported by recent {news['event_type']} news: '{news['headline']}'."
            
        return reason

    def attempt_signal_generation(self, asset: str, data: Dict) -> Tuple[bool, str, Dict]:
        """Runs rejection rules and builds the final signal object."""
        # Check Rules
        if data['setup']['risk_reward_ratio'] < 1.0:
            return False, "Rejected Rule 2: Low RRR", {}
            
        if data['quality']['status'] == 'failed':
            return False, "Rejected Rule 3: Data Quality Failure", {}
            
        # If passed, build object
        signal_record = {
            "internal_symbol": asset,
            "direction": data['setup']['direction'],
            "trigger_reason": self._build_trigger_reason(data['setup'], data['tech'], data['news']),
            "confidence": data['fusion_score'],
            "entry_price": data['setup']['entry'],
            "stop_loss": data['setup']['stop_loss'],
            "target_1": data['setup']['target_1'],
            "evidence_blob": json.dumps(data) # Store entire state snapshot for audit
        }
        
        return True, "Signal Generated", signal_record
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/audit/signals/latest`

**Response Payload (JSON):**
```json
{
  "signal_id": 8841,
  "symbol": "US_EQ_NVDA",
  "direction": "long",
  "trigger_reason": "Flag and Pole Breakout (Bullish) detected. Confirmed by high volume breakout. Supported by recent earnings news: 'NVDA crushes Q3 estimates'.",
  "entry_price": 850.50,
  "stop_loss": 810.00,
  "target_1": 930.00,
  "confidence": 0.88,
  "status": "active",
  "created_at": "2026-05-12T14:30:00Z"
}
```

---

#### UI / UX Design Specifications

##### AI Alerts Ledger (`#alertsView`)

The main feed where users consume generated signals.

##### Design Tokens

| Element | Style |
|---|---|
| **Signal Row Container** | `border-left: 4px solid var(--bullish-green)` (Dynamic based on direction) |
| **Trigger Reason Text**| `font-size: 0.95rem; line-height: 1.5; color: #cbd5e1` (Readable body text) |
| **Evidence JSON Viewer**| `background: #0f172a; border-radius: 6px; padding: 12px; font-family: monospace` |

##### User Interaction Flow
1. **Real-time Arrival:** A new signal flashes briefly (`animation: highlightFade 2s`) as it prepends to the top of the ledger.
2. **Reading the Rationale:** The `trigger_reason` is prominently displayed. If the text is long, it is clamped to 2 lines with a "Read More" expansion toggle.
3. **Audit Trail Inspection:** A small `[ {} View Raw Evidence ]` button allows technical users to open a modal displaying the raw `evidence_blob` JSON, proving exactly what data the system saw at the millisecond the signal was generated.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Database Blob Storage:** Storing the entire `evidence_blob` JSON in the PostgreSQL `signals` table will cause the database size to balloon quickly. **Improvement:** Write the `evidence_blob` to an object in MinIO (e.g., `s3://stockai-artifacts/evidence/signal_8841.json`) and only store the S3 path in the relational database.

##### UI/UX Roadmap

1. **LLM Signal Summarization:** Instead of the string-templated `_build_trigger_reason`, pass the raw evidence JSON to the local LLaMA3 model and ask it to write a 2-sentence "Analyst Summary" of the trade in natural, conversational English, creating a much more human-like user experience.

---

### Feature 19: ML Model Lifecycle & Governance (Deep Specification)

#### Overview

The ML Model Lifecycle & Governance system manages the full lifecycle of machine learning models — from training through production deployment and retirement. It uses **MLflow** for experiment tracking, **Optuna** for hyperparameter optimization, **PSI-based drift detection**, and a strict **champion-challenger governance model** requiring human approval before production promotion. The platform supports 12 architectures including **LightGBM**, **CNN-BiLSTM**, and **Temporal Fusion Transformers (TFT)**.

---

#### Architecture & Data Flow

```mermaid
graph TD
    DATA[(Feature Store)] --> TRAIN[Model Training]
    TRAIN -->|Optuna HPO| MLFLOW[(MLflow Tracking)]
    MLFLOW --> CAND[Candidate Model]
    CAND --> DRIFT[Drift Detector PSI]
    DRIFT -->|PSI < 0.10| STABLE[Stable]
    DRIFT -->|PSI > 0.20| ALERT[Drift Alert]
    CAND --> APPROVE{Human Approval}
    APPROVE -->|Approved| PROD[Production Champion]
    APPROVE -->|Rejected| REJECT[Rejected]
    PROD --> INFER[Inference API]
    PROD --> ROLLBACK[Rollback if Issues]
```

---

#### Detailed Configuration Specifications

##### Hyperparameter Optimization (Optuna Search Spaces)

| Model | Hyperparameter | Search Range | Type |
|---|---|---|---|
| LightGBM | `num_leaves` | 20 - 150 | Integer |
| LightGBM | `learning_rate`| 0.01 - 0.2 | Float (log) |
| CNN-BiLSTM | `dropout_rate` | 0.1 - 0.5 | Float |
| CNN-BiLSTM | `lstm_units` | 32, 64, 128 | Categorical |

##### Drift Detection (Population Stability Index)

The PSI metric detects if the distribution of a feature today differs significantly from the distribution when the model was trained.

| PSI Score | Meaning | Action Triggered |
|---|---|---|
| **< 0.10** | Stable | None |
| **0.10 - 0.20** | Moderate Shift | Log Warning |
| **> 0.20** | Significant Drift | Block promotion, trigger alert |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/monitoring/drift.py`

```python
import numpy as np
import pandas as pd

def calculate_psi(expected: pd.Series, actual: pd.Series, buckets: int = 10) -> float:
    """
    Calculates Population Stability Index to detect feature drift.
    """
    # Create bin edges based on the expected (training) data distribution
    breakpoints = np.arange(0, buckets + 1) / (buckets) * 100
    bins = np.percentile(expected, breakpoints)
    
    # Handle duplicate bin edges (can happen if data is highly skewed/0-heavy)
    bins = np.unique(bins)
    
    # Calculate frequencies in each bucket
    expected_percents = np.histogram(expected, bins)[0] / len(expected)
    actual_percents = np.histogram(actual, bins)[0] / len(actual)
    
    # Replace 0 with tiny epsilon to prevent division by zero or log(0)
    expected_percents = np.where(expected_percents == 0, 0.0001, expected_percents)
    actual_percents = np.where(actual_percents == 0, 0.0001, actual_percents)
    
    # PSI Formula: sum((Actual% - Expected%) * ln(Actual% / Expected%))
    psi_value = np.sum((actual_percents - expected_percents) * np.log(actual_percents / expected_percents))
    
    return float(psi_value)
```

##### Source File: `services/api/routers/governance.py`

```python
@router.post("/{model_id}/promote")
async def promote_model(model_id: str, db: AsyncSession, current_user = Depends(require_role(["admin"]))):
    """
    Champion-Challenger Promotion Logic. Only Admins can execute.
    """
    # 1. Fetch model
    candidate = await get_model_run(db, model_id)
    if candidate.status != "candidate":
        raise HTTPException(400, "Only 'candidate' models can be promoted.")
        
    # 2. Check drift blocks
    if candidate.max_psi_score > 0.20:
        raise HTTPException(400, "Cannot promote: Significant feature drift detected (>0.20 PSI).")
        
    # 3. Demote current champion
    await demote_current_champion(db, asset_type=candidate.asset_type)
    
    # 4. Promote candidate
    candidate.status = "production"
    candidate.is_champion = True
    candidate.promoted_by = current_user.username
    candidate.promoted_at = datetime.utcnow()
    
    # 5. Log audit trail
    await log_audit_event(db, action="MODEL_PROMOTION", user=current_user.username, details=f"Promoted {model_id} to Champion.")
    
    await db.commit()
    return {"status": "success", "message": f"{model_id} is now in production."}
```

---

#### API & Data Contracts

##### Request: `GET /api/v1/models/status/US_EQ`

**Response Payload (JSON):**
```json
{
  "asset_class": "US_EQ",
  "champion": {
    "model_id": "lgbm_v4_891",
    "architecture": "LightGBM",
    "accuracy": 0.58,
    "promoted_by": "admin_user",
    "running_since": "2026-04-15T00:00:00Z"
  },
  "challengers": [
    {
      "model_id": "cnn_bilstm_v1_004",
      "status": "candidate",
      "accuracy": 0.61,
      "max_drift_psi": 0.05
    }
  ]
}
```

---

#### UI / UX Design Specifications

##### AI Models Governance Dashboard (`#modelsView`)

This view allows Admins to review and approve models.

##### Design Tokens

| Element | Style |
|---|---|
| **Champion Crown Icon**| `color: #eab308; font-size: 1.2rem;` (Gold) |
| **PSI Safe Bar** | `background: #10b981; width: 5%` (Green, small fill) |
| **PSI Danger Bar** | `background: #ef4444; width: 25%` (Red, large fill) |
| **Action Button** | `background: transparent; border: 1px solid #3b82f6; color: #3b82f6; border-radius: 4px` |

##### User Interaction Flow
1. **Comparison View:** The UI shows the Current Champion on the left and the Top Challenger on the right. Key metrics (Accuracy, F1, Max Drawdown) are displayed side-by-side with green/red arrows indicating whether the Challenger is better or worse.
2. **Drift Warning:** If the Challenger has PSI > 0.20, the "Promote to Production" button is strictly `disabled`. A red warning text explains why.
3. **Approval Modal:** If the Admin clicks "Promote", a confirmation modal appears requiring them to type the word "PROMOTE" to prevent accidental clicks, emphasizing the severity of swapping a live trading model.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Cold Start Latency:** When a new Champion is promoted, the FastAPI workers must load the `.pkl` or `.pt` model file from disk into RAM. For large PyTorch models, this causes a 2-5 second latency spike on the first prediction. **Improvement:** Implement a Model Warm-up hook that loads the new model into memory in a background thread *before* swapping the inference pointer.
2. **ONNX Export:** **Improvement:** Standardize all model outputs (Sklearn, LightGBM, PyTorch) by exporting them to ONNX format. This allows the Inference API to use a single, highly optimized C++ ONNX Runtime engine rather than maintaining distinct prediction logic for 12 different frameworks.

---

### Feature 20: Paper Trading & Automation Bots (Deep Specification)

#### Overview

The Paper Trading & Automation Bot Engine provides a safe, virtual environment to execute and track trades generated by the StockAI platform. It operates entirely on virtual currency with strict separation from live brokerage APIs (`ENABLE_REAL_MONEY_TRADING=false`). The system includes a ledger for tracking portfolio performance and a rule-based Bot Engine that automates paper trade execution based on user-defined parameters.

---

#### Architecture & Data Flow

```mermaid
graph TD
    SIGNAL[(signals)] --> BOT[Bot Engine]
    RULE[User defined Bot Rules] --> BOT
    BOT -->|Criteria Match| EXEC[Paper Trade Executor]
    MANUAL[Manual Trade Button] --> EXEC
    EXEC --> SIZER[Position Sizer]
    SIZER --> COST[Virtual Cost Model]
    COST --> LEDGER[(paper_trades_ledger)]
    LEDGER --> PORTFOLIO[Portfolio Dashboard]
    
    subgraph Periodic Monitor
        LEDGER_OPEN[(Open Trades)] --> MONITOR[Price Monitor]
        PRICE[Current Price Feed] --> MONITOR
        MONITOR -->|Hit Target| CLOSE_TGT[Close Trade]
        MONITOR -->|Hit Stop| CLOSE_SL[Close Trade]
    end
```

---

#### Detailed Configuration Specifications

##### Autonomous Bot Rule Schema

When a user creates a Bot, they define a JSON schema of rules that the Bot Engine evaluates against incoming signals.

```json
{
  "bot_name": "Conservative US Tech Longs",
  "status": "active",
  "rules": {
    "allowed_assets": ["US_EQ_AAPL", "US_EQ_MSFT", "US_EQ_NVDA"],
    "allowed_directions": ["long"],
    "min_confidence": 0.80,
    "min_rrr": 2.0,
    "required_setup": "Flag and Pole Breakout",
    "max_active_trades": 3
  },
  "risk_params": {
    "risk_per_trade_pct": 0.01,
    "auto_kill_drawdown_pct": 0.05
  }
}
```

---

#### Code-Level Implementation Details

##### Source File: `market_ai/automation/bot_engine.py`

```python
from sqlalchemy.orm import Session
from typing import List

class BotExecutionEngine:
    def __init__(self, db: Session):
        self.db = db

    def evaluate_signal_against_bots(self, signal: dict, active_bots: List[dict]):
        """Runs whenever a new signal is generated."""
        for bot in active_bots:
            if self._matches_rules(signal, bot['rules']):
                # Check portfolio constraints
                open_trades = self._get_open_trade_count(bot['id'])
                if open_trades >= bot['rules']['max_active_trades']:
                    logger.info(f"Bot {bot['id']} skipped signal: Max trades reached.")
                    continue
                    
                # Execute Trade
                self._execute_paper_trade(signal, bot)

    def _matches_rules(self, signal: dict, rules: dict) -> bool:
        """Evaluates strict dictionary matching."""
        if rules.get('allowed_assets') and signal['internal_symbol'] not in rules['allowed_assets']:
            return False
        if rules.get('allowed_directions') and signal['direction'] not in rules['allowed_directions']:
            return False
        if rules.get('min_confidence') and signal['confidence'] < rules['min_confidence']:
            return False
        if rules.get('min_rrr') and signal['setup_evidence']['risk_reward_ratio'] < rules['min_rrr']:
            return False
        return True
```

##### Source File: `services/worker/tasks/paper_monitor.py`

This Celery task runs every minute to check if open paper trades have hit their targets or stop losses.

```python
@celery_app.task
def monitor_open_paper_trades():
    db = next(get_db())
    open_trades = db.query(PaperTrade).filter(PaperTrade.status == 'open').all()
    
    for trade in open_trades:
        current_price = fetch_latest_price(trade.internal_symbol)
        
        # Check Long positions
        if trade.direction == 'long':
            if current_price >= trade.target:
                close_trade(db, trade.id, current_price, reason="target_hit")
            elif current_price <= trade.stop_loss:
                close_trade(db, trade.id, current_price, reason="stop_loss_hit")
                
        # Check Short positions
        elif trade.direction == 'short':
            if current_price <= trade.target:
                close_trade(db, trade.id, current_price, reason="target_hit")
            elif current_price >= trade.stop_loss:
                close_trade(db, trade.id, current_price, reason="stop_loss_hit")
```

---

#### API & Data Contracts

##### Request: `POST /api/v1/paper/bots/kill-switch`

**Response Payload (JSON):**
```json
{
  "status": "success",
  "message": "Kill switch engaged.",
  "data": {
    "bots_paused": 4,
    "open_trades_closed_at_market": 12,
    "realized_pnl_impact": -145.20
  }
}
```

---

#### UI / UX Design Specifications

##### Paper Trading Portfolio (`#paperTradesView`)

##### Design Tokens

| Element | Style |
|---|---|
| **Global Kill Switch**| `background: #dc2626; color: white; padding: 12px 24px; border-radius: 8px; font-weight: bold; box-shadow: 0 4px 14px rgba(220, 38, 38, 0.4)` |
| **PnL Positive** | `color: #10b981; font-family: 'JetBrains Mono', monospace` |
| **PnL Negative** | `color: #ef4444; font-family: 'JetBrains Mono', monospace` |

##### User Interaction Flow
1. **Bot Creation:** User clicks "New Bot". A sliding panel opens with a JSON-like form allowing them to set the rule parameters.
2. **Active Monitoring:** The main view shows a data table of "Open Trades". The "Current Price" and "Unrealized PnL" columns update via polling every 10 seconds.
3. **Manual Intervention:** Every row in the Open Trades table has a small "Close at Market" button, allowing the user to exit the virtual trade early.
4. **Panic Button:** The giant red **Global Kill Switch** is always visible. Clicking it throws a confirmation modal. Approving it fires the `/kill-switch` API, immediately liquidating all virtual positions and pausing all bots.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Monitor Task Granularity:** `monitor_open_paper_trades` currently fetches current prices. If there are 500 open trades, this could hit rate limits or cause lag. **Improvement:** Rather than the monitor querying prices, invert the architecture: whenever the Data Ingestion pipeline writes new `ohlcv_bars`, trigger an event that pushes the new prices directly to the monitor engine.

##### UI/UX Roadmap

1. **Virtual Equity Curve:** Add an interactive line chart tracking the virtual portfolio's total equity over time, rather than just showing a single static "Total PnL" number.
2. **Trade Replay:** Add a button to closed paper trades that opens a chart showing exactly where the bot entered and exited historically.

---

### Feature 21: Daily Intelligence Reports (Deep Specification)

#### Overview

The Daily Intelligence Reports engine generates automated, comprehensive market summaries. These reports synthesize the day's backfill ingestion, newly detected technical setups, major news events, and portfolio performance into highly readable Markdown, PDF, and JSON formats. Reports can be scheduled for delivery or downloaded on demand.

---

#### Architecture & Data Flow

```mermaid
graph TD
    SCHEDULE[Celery Beat Schedule] --> GEN[Report Generator]
    API[User On-Demand Request] --> GEN
    
    DB_SIG[(signals)] --> GEN
    DB_NEWS[(news_events)] --> GEN
    DB_PORT[(paper_trades_ledger)] --> GEN
    DB_BT[(backtest_runs)] --> GEN
    
    GEN --> MD[Markdown Formatter]
    GEN --> PDF[PDF Renderer]
    
    MD --> STORE[(MinIO /reports)]
    PDF --> STORE
    
    STORE --> DASH[Frontend Reports View]
    STORE --> EMAIL[Email / Telegram Dispatch]
```

---

#### Detailed Configuration Specifications

##### Report Template Structure (Markdown)

The report generator utilizes Jinja2 templates to compile data.

```markdown
# StockAI Daily Intelligence: {{ date }}

## Market Overview
- Total Signals Generated: {{ metrics.signals_total }}
- Top Sector Momentum: {{ metrics.top_sector }}

## High-Conviction Setups (5-Star & Above)
{% for setup in top_setups %}
### {{ setup.symbol }} - {{ setup.direction | upper }}
- **Reason:** {{ setup.trigger_reason }}
- **Entry:** {{ setup.entry }} | **Target:** {{ setup.target }} | **RRR:** {{ setup.rrr }}
- **Confidence:** {{ setup.confidence * 100 }}%
{% endfor %}

## Event Risk Matrix
{% for event in high_impact_news %}
- **{{ event.symbol }}**: {{ event.headline }} (Sentiment: {{ event.sentiment }})
{% endfor %}
```

---

#### Code-Level Implementation Details

##### Source File: `market_ai/reporting/generator.py`

```python
import markdown
from weasyprint import HTML
import boto3
from datetime import datetime

class ReportGenerator:
    def __init__(self, db_session, minio_client):
        self.db = db_session
        self.s3 = minio_client

    def render_pdf(self, markdown_text: str, filename: str) -> str:
        """
        Converts Markdown to PDF using python-markdown and WeasyPrint,
        applying custom CSS for professional financial styling.
        """
        # 1. Convert MD to HTML
        html_content = markdown.markdown(markdown_text, extensions=['tables', 'fenced_code'])
        
        # 2. Inject CSS for print styling
        css = """
        <style>
            body { font-family: 'Inter', sans-serif; color: #333; line-height: 1.6; }
            h1 { color: #1e293b; border-bottom: 2px solid #3b82f6; padding-bottom: 10px; }
            table { width: 100%; border-collapse: collapse; margin-bottom: 20px; }
            th, td { border: 1px solid #e2e8f0; padding: 12px; text-align: left; }
            th { background-color: #f8fafc; }
            .disclaimer { font-size: 0.8rem; color: #64748b; text-align: center; margin-top: 50px; }
        </style>
        """
        full_html = f"<!DOCTYPE html><html><head>{css}</head><body>{html_content}<div class='disclaimer'>For Research Purposes Only - Not Financial Advice</div></body></html>"
        
        # 3. Render PDF to memory
        pdf_bytes = HTML(string=full_html).write_pdf()
        
        # 4. Upload to MinIO
        s3_path = f"reports/pdf/{filename}"
        self.s3.put_object(
            Bucket='stockai-artifacts',
            Key=s3_path,
            Body=pdf_bytes,
            ContentType='application/pdf'
        )
        return s3_path
```

---

#### API & Data Contracts

##### Request: `POST /api/v1/reports/generate` (Admin Only)

**Payload:**
```json
{
  "report_type": "daily",
  "target_date": "2026-05-12",
  "include_crypto": false
}
```

**Response (JSON):**
```json
{
  "status": "success",
  "report_id": 412,
  "download_urls": {
    "markdown": "http://localhost:9001/stockai-artifacts/reports/md/daily_2026-05-12.md",
    "pdf": "http://localhost:9001/stockai-artifacts/reports/pdf/daily_2026-05-12.pdf"
  }
}
```

---

#### UI / UX Design Specifications

##### Intelligence Reports Archive (`#reportsView`)

##### Design Tokens

| Element | Style |
|---|---|
| **PDF Icon** | `color: #ef4444; font-size: 1.5rem;` |
| **MD Icon** | `color: #3b82f6; font-size: 1.5rem;` |
| **Report Card** | `background: rgba(30, 41, 59, 0.5); transition: transform 0.2s` |

##### User Interaction Flow
1. **Gallery View:** Reports are displayed as a masonry grid of cards, sorted by newest first.
2. **Inline Reading:** Clicking a report card expands an inline Markdown viewer. The text is rendered via `marked.js` and styled with GitHub-flavored markdown CSS rules (`.markdown-body`).
3. **Downloading:** A sticky action bar at the top of the viewer contains a "Download PDF" button. Clicking it hits the MinIO presigned URL, triggering a browser download (`download` attribute).

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **PDF Generation Blocking:** Generating a 15-page PDF via WeasyPrint can take 3-5 seconds and uses heavy CPU. **Improvement:** Move the `render_pdf` call exclusively to a dedicated Celery queue (`celery -A services.worker.celery_app worker -Q rendering`) so it doesn't block data ingestion workers.

##### UI/UX Roadmap

1. **Report Subscriptions:** Add a UI module where users can input their email address and select specific report types to receive automatically via an SMTP integration (e.g., SendGrid) at 8:00 AM local time daily.

---

### Feature 22: Notifications & Webhooks (Deep Specification)

#### Overview

The Notifications & Webhooks engine is responsible for dispatching critical system alerts, high-confidence trading signals, and daily report summaries to external channels. It primarily supports **Telegram** integration and generic **HTTP Webhooks**. The system is designed to be asynchronous, ensuring that slow network requests to third-party APIs do not block core platform execution.

---

#### Architecture & Data Flow

```mermaid
graph TD
    EVENT[System Event / Signal] --> DISPATCH[Notification Dispatcher]
    DISPATCH --> |Enqueue Task| REDIS[(Redis Queue)]
    REDIS --> WORKER[Celery Notification Worker]
    
    WORKER --> TELEGRAM[Telegram API]
    WORKER --> WEBHOOK[External Webhook URL]
    
    TELEGRAM --> |Success/Fail| LOG[(audit_logs)]
    WEBHOOK --> |Success/Fail| LOG
    
    WORKER --> |Fail| RETRY{Retry Logic}
    RETRY --> |Max Retries Reached| DEAD[Dead Letter Queue]
```

---

#### Detailed Configuration Specifications

##### Alert Severity Matrix

| Severity | Alert Type | Delivery Protocol | Retries |
|---|---|---|---|
| `CRITICAL` | DB Down, Drift > 0.20 | Telegram (Immediate) | 5 (Exponential) |
| `HIGH` | 5-Star Signal Generated | Telegram + Webhook | 3 |
| `MEDIUM` | Paper Trade Executed | Telegram (Silent) | 1 |
| `INFO` | Daily Report Ready | Webhook Only | 0 |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/automation/alerts.py`

```python
import requests
import json
from celery import Task
from celery.exceptions import MaxRetriesExceededError

@celery_app.task(bind=True, max_retries=3, default_retry_delay=5)
def async_dispatch_telegram(self, message: str, silent: bool = False):
    """
    Sends a message via Telegram Bot API with exponential backoff.
    """
    token = settings.telegram_bot_token
    chat_id = settings.telegram_chat_id
    
    if not token or not chat_id:
        logger.warning("Telegram dispatch skipped: Credentials not configured.")
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "MarkdownV2",
        "disable_notification": silent,
        "disable_web_page_preview": True
    }
    
    try:
        response = requests.post(url, json=payload, timeout=5.0)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        logger.error(f"Telegram API failed: {exc}")
        try:
            # Exponential backoff: 5s, 10s, 20s
            backoff = self.default_retry_delay * (2 ** self.request.retries)
            self.retry(exc=exc, countdown=backoff)
        except MaxRetriesExceededError:
            logger.critical("Failed to send Telegram alert after 3 retries. Message dropped.")
```

---

#### API & Data Contracts

##### Request: `POST /api/v1/system/test-webhook` (Admin Only)

**Payload:**
```json
{
  "test_message": "Hello from StockAI",
  "url": "https://webhook.site/your-custom-url"
}
```

**Webhook Delivery Payload Schema (Example: Signal):**
```json
{
  "event": "signal_generated",
  "timestamp": "2026-05-12T14:30:00Z",
  "data": {
    "symbol": "IN_EQ_TCS",
    "direction": "long",
    "confidence": 0.92,
    "entry": 3850.00,
    "targets": [3950.00, 4000.00]
  },
  "meta": {
    "environment": "prod",
    "version": "1.0.0"
  }
}
```

---

#### UI / UX Design Specifications

##### Notifications Settings Panel (`#systemView` -> Integrations)

Admins configure webhook URLs and Telegram credentials here.

##### Design Tokens

| Element | Style |
|---|---|
| **Input Fields** | `background: rgba(0,0,0,0.3); border: 1px solid var(--glass-border); color: #e2e8f0` |
| **Test Button** | `background: #3b82f6; hover: background: #2563eb` |
| **Status Indicator**| `width: 8px; height: 8px; border-radius: 50%` (Green for Connected, Gray for Unconfigured) |

##### User Interaction Flow
1. **Configuration:** User pastes their `TELEGRAM_BOT_TOKEN` into a password-masked input field.
2. **Testing:** User clicks "Send Test Message".
3. **Feedback:** A spinner appears on the button. The frontend polls for a success response from the backend. 
4. **Toast:** "Test message sent successfully to Chat ID: 12345678." The status indicator turns green.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Dead Letter Queue (DLQ):** Currently, if a task fails 3 times, it is dropped and logged. **Improvement:** Configure Celery to route permanently failed tasks to a specific Redis list (DLQ). Create an API endpoint to allow admins to view and manually replay dropped messages.
2. **Webhook Signature Validation:** Currently, webhooks are sent as plain JSON. **Improvement:** Implement HMAC-SHA256 signatures in the `X-StockAI-Signature` header, signed with a configurable webhook secret, so receivers can cryptographically verify the payload originated from StockAI.

##### UI/UX Roadmap

1. **Notification Routing Rules:** Build a UI to allow users to set fine-grained routing. (e.g., "Send System Errors to Webhook A", "Send Trading Signals to Telegram", "Send Paper Trade Executions to Webhook B").

---

### Feature 23: Frontend Dashboard (Deep Specification)

#### Overview

The StockAI Frontend Dashboard is a fully responsive, single-page web application built with **Vanilla JavaScript (ES6+)** and **Vanilla CSS**. It entirely avoids heavy frameworks like React or Vue in favor of raw performance and direct DOM manipulation. The UI employs a premium **"Glassmorphism"** aesthetic tailored for financial analysts, featuring interactive charts, real-time data tables, and dynamic visual indicators.

---

#### Architecture & Data Flow

```mermaid
graph TD
    BROWSER[Client Browser] -->|Static Assets| NGINX[Nginx :3005]
    BROWSER -->|REST API Calls| NGINX
    NGINX -->|Reverse Proxy /api/| API[FastAPI :8000]
    API --> DB[(TimescaleDB)]
    API -->|JSON Data| BROWSER
    BROWSER -->|DOM Update| UI[Glassmorphic UI]
```

---

#### Detailed Configuration Specifications

##### Design System (CSS Tokens)

The entire application relies on a strict set of CSS variables defined in `:root`.

```css
:root {
    /* Color Palette */
    --bg-dark: #0f172a; /* Slate 900 */
    --text-main: #f8fafc; /* Slate 50 */
    --text-muted: #94a3b8; /* Slate 400 */
    
    /* Functional Colors */
    --bullish: #10b981; /* Emerald 500 */
    --bearish: #ef4444; /* Red 500 */
    --accent: #3b82f6; /* Blue 500 */
    --warning: #f59e0b; /* Amber 500 */

    /* Glassmorphism */
    --glass-bg: rgba(30, 41, 59, 0.6);
    --glass-border: rgba(255, 255, 255, 0.08);
    --glass-blur: blur(16px);
    
    /* Typography */
    --font-sans: 'Inter', system-ui, -apple-system, sans-serif;
    --font-mono: 'JetBrains Mono', 'Fira Code', monospace;
}
```

##### Layout Grid

The layout uses a fixed CSS Grid, ensuring the sidebar and header never scroll, while the main content area scrolls independently.

```css
.app-container {
    display: grid;
    grid-template-columns: 240px 1fr;
    grid-template-rows: 64px 1fr;
    height: 100vh;
    overflow: hidden;
}
```

---

#### Code-Level Implementation Details

##### Source File: `services/frontend/app.js`

To maintain performance without a Virtual DOM, the application uses template literals and granular DOM updates.

```javascript
// State Management
const state = {
    currentView: 'dashboard',
    assets: [],
    activeSymbol: 'US_EQ_AAPL',
    apiLatency: 0
};

// API Wrapper
async function fetchAPI(endpoint, options = {}) {
    const startTime = performance.now();
    try {
        // Nginx proxies /api/v1 to the backend container
        const response = await fetch(`/api/v1${endpoint}`, {
            ...options,
            headers: {
                'Authorization': `Bearer ${sessionStorage.getItem('token')}`,
                'Content-Type': 'application/json'
            }
        });
        
        if (response.status === 401) handleUnauthorized();
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        
        state.apiLatency = Math.round(performance.now() - startTime);
        updateLatencyIndicator();
        
        return await response.json();
    } catch (err) {
        showToast(`API Error: ${err.message}`, 'error');
        return null;
    }
}

// Granular DOM Update (Avoids innerHTML re-renders of the whole page)
function updatePriceTicker(price, change) {
    const tickerEl = document.getElementById('priceTicker');
    const colorClass = change >= 0 ? 'text-bullish' : 'text-bearish';
    
    tickerEl.textContent = `$${price.toFixed(2)}`;
    tickerEl.className = `font-mono text-2xl font-bold ${colorClass}`;
    
    // Micro-animation trigger
    tickerEl.classList.add('flash-update');
    setTimeout(() => tickerEl.classList.remove('flash-update'), 300);
}
```

---

#### API & Data Contracts

The frontend expects a standardized error format from the backend.

**Error Response Schema:**
```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Invalid timeframe specified.",
    "details": ["Timeframe must be one of: 1d, 1wk, 1mo"]
  }
}
```

---

#### UI / UX Design Specifications

##### Micro-Animations & Feedback

To make the app feel premium, interactions require visual feedback.

1. **Button Hover:** `transform: translateY(-1px); box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);`
2. **Button Active (Click):** `transform: translateY(0); scale: 0.98;`
3. **Data Update Flash:** When a live price updates, the cell background briefly flashes `rgba(255,255,255,0.2)` and fades out over 300ms using a CSS transition.
4. **Skeleton Loaders:** Before API data arrives, tables render rows with a sweeping gradient animation (`animation: shimmer 1.5s infinite linear`) to indicate loading without freezing the UI.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **JavaScript Bundle Size:** Currently, `app.js` is a single monolithic file. **Improvement:** Implement ES6 modules (`type="module"`) to split the code into logical chunks (`api.js`, `chart.js`, `views.js`). Set up a lightweight bundler like Vite to minify and obfuscate the code for production, while preserving the "no-framework" ethos.
2. **Charting Library:** If the native Canvas API implementation becomes too complex to maintain (e.g., adding panning, zooming, and drawing tools). **Improvement:** Migrate strictly the charting component to **Lightweight Charts by TradingView**, which is framework-agnostic, extremely fast, and heavily optimized for financial data.

##### UI/UX Roadmap

1. **Keyboard Shortcuts:** Financial analysts rely heavily on keyboards. **Improvement:** Add a global event listener mapping keys to actions (e.g., `Ctrl+K` opens a command palette to quickly switch symbols, `/` focuses the search bar, `Esc` closes modals).

---

### Feature 24: Monitoring, Backup & DR (Deep Specification)

#### Overview

StockAI employs an enterprise-grade observability and disaster recovery stack. **Prometheus** scrapes operational metrics from the FastAPI backend and Celery workers, visualizing them in **Grafana**. To prevent data loss, automated daily tasks securely encrypt and back up the TimescaleDB database and SQLite training caches to an S3-compatible **MinIO** object store.

---

#### Architecture & Data Flow

```mermaid
graph TD
    subgraph Observability
        API[FastAPI /metrics] -->|Scrape| PROM[Prometheus :9090]
        CEL[Celery Workers] -->|Metrics| PROM
        PROM --> GRAF[Grafana :3002]
        GRAF --> DASH[Ops Dashboards]
    end

    subgraph Backup & Disaster Recovery
        SCHED[Celery Beat Schedule] --> BACKUP[Backup Task]
        BACKUP -->|pg_dump| DB[(TimescaleDB)]
        DB --> DUMP[SQL Dump File]
        DUMP --> ENCRYPT[AES-256 Encryption]
        ENCRYPT --> MINIO[(MinIO S3 Bucket)]
    end
```

---

#### Detailed Configuration Specifications

##### Prometheus Target Configuration (`prometheus.yml`)

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'fastapi'
    static_configs:
      - targets: ['api:8000']
  
  - job_name: 'celery'
    static_configs:
      - targets: ['flower:5555'] # Flower exposes Prometheus metrics
```

##### Backup Configuration

| Variable | Default | Purpose |
|---|---|---|
| `MINIO_BUCKET` | `stockai-artifacts` | Destination bucket |
| Backup Path | `/backups/db/` | Folder inside bucket |
| `BACKUP_ENCRYPTION_KEY` | `""` (Required) | AES-256 key for securing SQL dumps |
| `BACKUP_RETENTION_DAYS` | `30` | Auto-deletes backups older than 30 days to save space |

---

#### Code-Level Implementation Details

##### Source File: `scripts/backup_database.py`

This script executes inside the API container, utilizing the `pg_dump` binary installed in the base image.

```python
import os
import subprocess
import boto3
from datetime import datetime
from cryptography.fernet import Fernet
import base64
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

def generate_key(password: str) -> bytes:
    """Derives a Fernet-compatible key from the env password."""
    salt = b'stockai_static_salt_123'
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=480000)
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))

def execute_backup():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dump_file = f"/tmp/stockai_backup_{timestamp}.sql"
    enc_file = f"{dump_file}.enc"
    
    # 1. Execute pg_dump
    db_url = os.environ.get("DATABASE_URL_SYNC")
    cmd = ["pg_dump", "-d", db_url, "-F", "c", "-f", dump_file]
    subprocess.run(cmd, check=True)
    
    # 2. Encrypt
    key = generate_key(os.environ.get("BACKUP_ENCRYPTION_KEY"))
    f = Fernet(key)
    with open(dump_file, "rb") as file_in:
        encrypted_data = file_in.read()
        
    encrypted_data = f.encrypt(encrypted_data)
        
    with open(enc_file, "wb") as file_out:
        file_out.write(encrypted_data)
        
    # 3. Upload to MinIO
    s3 = boto3.client('s3', endpoint_url="http://minio:9000",
                      aws_access_key_id=os.environ.get("MINIO_ACCESS_KEY"),
                      aws_secret_access_key=os.environ.get("MINIO_SECRET_KEY"))
                      
    s3.upload_file(enc_file, "stockai-artifacts", f"backups/db/stockai_backup_{timestamp}.sql.enc")
    
    # 4. Cleanup temp files
    os.remove(dump_file)
    os.remove(enc_file)
```

---

#### API & Data Contracts

##### Request: `GET /metrics`

**Response Payload (Prometheus Text Format):**
```text
# HELP api_requests_total Total API requests
# TYPE api_requests_total counter
api_requests_total{method="GET",path="/api/v1/system/info",status="200"} 14532
# HELP db_query_duration_seconds Database query latency
# TYPE db_query_duration_seconds histogram
db_query_duration_seconds_bucket{le="0.01"} 1204
db_query_duration_seconds_bucket{le="0.05"} 1420
db_query_duration_seconds_sum 15.42
db_query_duration_seconds_count 1450
```

---

#### UI / UX Design Specifications

##### System Operations Panel (`#systemView`)

The backup status is explicitly displayed to admins.

##### Design Tokens

| Element | Style |
|---|---|
| **Last Backup Success** | `color: #10b981; font-family: monospace` (e.g., `4 hours ago`) |
| **Backup Status Alert**| `color: #ef4444` (If last backup is > 24h old, red warning icon appears) |

##### User Interaction Flow
1. **Manual Trigger:** An admin clicks "Trigger Manual Backup".
2. **API Call:** A POST request hits `/api/v1/system/backup`.
3. **Asynchronous Execution:** The API immediately returns a 202 Accepted. A Celery task is spawned.
4. **Polling:** The frontend polls the task status.
5. **Completion:** When complete, a toast appears: "Backup successful. 452MB uploaded to MinIO." The "Last Backup" timestamp updates instantly.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **pg_dump limitations:** `pg_dump` takes a logical backup, locking tables momentarily and consuming heavy CPU/Disk IO. For a 50GB+ TimescaleDB instance, this is inefficient. **Improvement:** Implement WAL (Write-Ahead Log) archiving using `pgBackRest` or `wal-g`. This allows continuous, incremental physical backups to MinIO and Point-in-Time Recovery (PITR).

##### UI/UX Roadmap

1. **Grafana Embedding:** Currently, users must open a separate tab on port `:3002` to see Grafana. **Improvement:** Configure Grafana to allow anonymous viewing from specific referrers, and embed the core System Health Grafana dashboard directly into the Frontend UI using an `<iframe>` within the `#systemView` panel.

---

### Feature 25: Offline Training Cache System (Deep Specification)

#### Overview

The Offline Training Cache System provides an isolated, high-performance local SQLite datastore specifically optimized for **offline machine learning model training**. By decoupling the ML training environment from the live TimescaleDB production instance, data scientists can execute high-volume data pulls and multi-threaded training runs without impacting the latency of the active signal generation platform. The system includes an automated audit suite to identify and repair gaps or staleness in the training data.

---

#### Architecture & Data Flow

```mermaid
graph LR
    subgraph Live Production
        API[FastAPI] --> TS[(TimescaleDB)]
    end

    subgraph Offline Research
        CLI[Download Script] -->|Batch Queries| TS
        CLI --> STORE[(SQLite Training Cache)]
        STORE --> AUDIT[Cache Auditor]
        AUDIT -->|Detect Issues| REPAIR[Repair Tool]
        REPAIR --> STORE
        STORE --> TRAIN[Model Training Pipeline]
    end
```

---

#### Detailed Configuration Specifications

##### Storage & Performance Tuning

SQLite is heavily tuned for read-heavy ML workflows rather than transactional integrity.

| PRAGMA Setting | Value | Why it's used |
|---|---|---|
| `journal_mode` | `WAL` | Write-Ahead Logging allows concurrent readers while writing. |
| `synchronous` | `NORMAL` | Sacrifices strict ACID durability (acceptable for cache) for 10x write speed. |
| `cache_size` | `-2000000` | Allocates ~2GB of RAM for the SQLite page cache to keep indexes in memory. |
| `mmap_size` | `2147483648`| Uses Memory-Mapped I/O for lightning-fast `SELECT *` operations. |

---

#### Code-Level Implementation Details

##### Source File: `market_ai/data/training_store.py`

```python
import sqlite3
import pandas as pd
from typing import List

class TrainingDataStore:
    def __init__(self, db_path: str = "market_ai/models/cache/training_data.db"):
        self.db_path = db_path
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        # Apply high-performance PRAGMAs
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA cache_size = -2000000")
        conn.execute("PRAGMA temp_store = MEMORY")
        return conn

    def _init_db(self):
        """Creates the wide table structure dynamically based on features."""
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ml_training_features (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    internal_symbol TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    open REAL, high REAL, low REAL, close REAL, volume INTEGER,
                    -- Core ML Features
                    sma_20 REAL, sma_50 REAL, rsi_14 REAL, macd_hist REAL,
                    dist_sma_20 REAL, volume_expansion INTEGER,
                    UNIQUE(internal_symbol, timestamp)
                )
            """)
            # Index for fast filtering by symbol and date bounds
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sym_time ON ml_training_features(internal_symbol, timestamp)")

    def upsert_features(self, df: pd.DataFrame) -> int:
        """
        Fast bulk insert/update.
        Requires dataframe columns to exactly match table schema.
        """
        with self._get_conn() as conn:
            # to_sql with if_exists='append' is slow for upserts. 
            # We use native SQLite UPSERT syntax.
            df.to_sql('temp_staging', conn, if_exists='replace', index=False)
            
            # Dynamically build columns string
            cols = ", ".join(df.columns)
            updates = ", ".join([f"{col}=excluded.{col}" for col in df.columns if col not in ('internal_symbol', 'timestamp')])
            
            query = f"""
                INSERT INTO ml_training_features ({cols})
                SELECT {cols} FROM temp_staging
                ON CONFLICT(internal_symbol, timestamp) DO UPDATE SET
                {updates};
            """
            cursor = conn.execute(query)
            conn.execute("DROP TABLE temp_staging")
            return cursor.rowcount

    def get_training_dataframe(self, symbol: str) -> pd.DataFrame:
        """Loads data into pandas. Extremely fast due to mmap PRAGMA."""
        with self._get_conn() as conn:
            query = "SELECT * FROM ml_training_features WHERE internal_symbol = ? ORDER BY timestamp ASC"
            return pd.read_sql(query, conn, params=(symbol,))
```

---

#### Command Line Interface (CLI) Use Cases

The cache is primarily managed by data scientists via CLI tools.

##### Example 1: Auditing the Cache

```bash
> python scripts/audit_training_cache.py --symbol US_EQ_NVDA

[INFO] Auditing cache for US_EQ_NVDA...
[WARN] 14 missing trading days detected between 2025-01-01 and 2025-12-31.
[FAIL] Feature 'macd_hist' contains 14% NaN values.
[INFO] Cache staleness: 4 days (Last record: 2026-05-08).
[ACTION REQUIRED] Run repair script before training.
```

##### Example 2: Repairing and Updating

```bash
> python scripts/repair_training_cache.py --symbol US_EQ_NVDA --apply

[INFO] Connecting to live TimescaleDB API...
[INFO] Fetching missing ranges...
[INFO] Calculating missing technical features...
[SUCCESS] Upserted 412 rows.
[INFO] Running PRAGMA optimize...
[SUCCESS] Cache repaired and ready for ML training.
```

---

#### Safety & Compliance Rules

1. **Isolation:** The training cache is strictly a downstream replica. Data flows only ONE WAY (TimescaleDB -> SQLite). Code is architecturally forbidden from pushing SQLite data back into the production database.
2. **Ephemeral Nature:** The `training_data.db` file is `.gitignore`'d. It is considered ephemeral and can be deleted and rebuilt from scratch at any time.

---

#### Continuous Improvement & Future Roadmap

##### Technical Debt & Optimization

1. **Parquet Migration:** While SQLite is excellent, it is still row-based. For columnar ML workloads (like LightGBM `Dataset` creation), Parquet is superior. **Improvement:** Modify the `TrainingDataStore` to save the cache as partitioned `.parquet` files (e.g., `cache/US_EQ_AAPL.parquet`), which load into Pandas/Polars 5-10x faster than SQLite queries and use heavy compression.

##### UI/UX Roadmap

1. **Admin Cache UI:** While designed for CLI, add a small panel in the `#modelsView` dashboard showing the cache size (MB), last updated timestamp, and a button to trigger a background Celery task that runs the download/repair script, removing the absolute requirement for SSH/CLI access to update the ML data.

---

## Part 3: Maintenance & Operations Manual

### 1. System Architecture Overview

StockAI is a containerized microservices platform for internal market research.

| Component | Technology | Port | Network |
|---|---|---|---|
| Frontend Dashboard | Vanilla JS/CSS | 3005 | Public |
| API | FastAPI + SQLAlchemy | 8000 | Public |
| Celery Workers | Celery + Redis | — | Private |
| Celery Beat | Scheduler | — | Private |
| Database | TimescaleDB (PostgreSQL 16) | 5432 | Private |
| Artifact Store | MinIO (S3-compatible) | 9000/9001 | Private |
| Model Tracking | MLflow | 5001 | Private |
| Celery Monitor | Flower | 5555 | Private |
| Metrics | Prometheus | 9090 | Private |
| Dashboards | Grafana | 3002 | Private |

**Only the Frontend and API are exposed externally. All other services are on the private Docker network.**

---

### 2. Core Workflow

```
Market Data → Data Quality → Technical Indicators → Chart/Candlestick Patterns
→ Trading Setup Playbooks → News + Official Events → Backtesting
→ ML Ranking → Explainable Research Signals → Charts + Reports
→ Monitoring + Audit + DR
```

---

### 3. Routine Maintenance Schedule

#### Daily Tasks (Automated via Celery Beat)

| Time (UTC) | Task | Celery Task |
|---|---|---|
| 10:30 | India EOD Ingestion | `ingest_indian_equities.run_india_eod_ingest` |
| 11:30 | Data Quality Check | `ingest_indian_equities.run_data_quality_check` |
| 12:00 | Corporate Action Check | `ingest_indian_equities.run_corporate_action_check` |
| 12:30 | Indicator Computation | `training.compute_indicators` |
| 13:00 | Pattern Detection | `training.detect_patterns` |
| 13:30 | Setup Evaluation | `training.evaluate_setups` |
| 14:00 | Signal Generation | `training.generate_signals` |
| 21:00 | US EOD Ingestion | `ingest_us_equities.run_us_eod_ingest` |
| 08:00 | News Ingestion | `maintenance.run_news_ingest` |
| 02:00 | Feature Drift Check | `check_drift.run_drift_check` |
| 03:00 | Database Backup | `maintenance.run_db_backup` |
| 06:00 | Daily Intelligence Report | `maintenance.generate_daily_report` |

#### Weekly Tasks (Automated)

| Schedule | Task | Notes |
|---|---|---|
| Sunday 04:00 UTC | Model Retraining | Requires human approval before promotion |

#### Monthly Tasks (Manual)

| Task | Purpose |
|---|---|
| Restore rehearsal | Test that backups are restorable |
| DR runbook review | Verify RTO/RPO targets |
| Data licensing review | Confirm all feeds are still licensed |
| News content policy review | Confirm no unlicensed content is stored |

---

### 4. Infrastructure Health Monitoring

#### Health Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /health` | Quick liveness check |
| `GET /api/v1/system/health/deep` | Deep check: PostgreSQL, Redis, MinIO latency |
| `GET /api/v1/system/info` | Environment info and safety gate status |
| `http://localhost:5555` | Flower — Celery worker and task monitor |
| `http://localhost:9090` | Prometheus — raw metrics |
| `http://localhost:3002` | Grafana — operational dashboards |

#### Key Prometheus Metrics

| Metric | Description |
|---|---|
| `api_request_count` | API request volume |
| `api_request_latency_seconds` | API latency |
| `api_error_rate` | Error rate |
| `celery_task_success_total` | Successful Celery tasks |
| `celery_task_failure_total` | Failed Celery tasks |
| `queue_backlog` | Celery queue depth |
| `ingestion_duration_seconds` | Time for each ingestion run |
| `indicator_compute_duration_seconds` | Indicator calculation time |
| `pattern_detect_duration_seconds` | Pattern detection time |
| `signal_generate_count` | Signals generated |
| `news_ingest_count` | News items ingested |
| `backup_success_total` | Successful backups |
| `drift_score` | Feature drift (PSI) score |

#### Active Alerts

Configure alerts for:

- Data stale or ingestion failed
- Worker down or Redis/PostgreSQL unavailable
- Backup failed
- High queue backlog
- Excessive API errors
- News crawler errors
- Model drift threshold breach
- Disk usage high
- Memory usage high

---

### 5. Data Pipeline Operations

#### Data Quality States

| Status | Meaning | Action |
|---|---|---|
| `clean` | Validated OHLCV | Normal |
| `warning` | Minor anomaly detected | Review before signal generation |
| `failed` | Critical validation failure | Block indicators and signals |
| `stale` | No fresh data received | Block signals, alert |
| `incomplete` | Session missing candles | Block pattern detection |
| `adjustment_pending` | Corporate action not applied | Block setup and signal generation |

#### Signal Blocking Rules

- Indicators are blocked when data quality is `failed`.
- Pattern detection is blocked when quality is `incomplete`.
- Setup generation is blocked when quality is `adjustment_pending`.
- Signal generation is blocked when quality is `stale` or `failed`.
- Dashboard shows data-quality warning when any block is active.

#### Manual Backfill

```bash
docker compose exec api python scripts/backfill_ohlcv.py \
  --symbols IN_EQ_RELIANCE,IN_EQ_TCS \
  --days 90

# Backfill is audit-logged automatically.
# Data quality check runs automatically after backfill.
# Duplicate records are prevented by uniqueness constraints.
```

---

### 6. Corporate Actions

Check the `corporate_actions` table for pending adjustments:

```sql
SELECT symbol, action_type, action_date, applied
FROM corporate_actions
WHERE applied = false
ORDER BY action_date DESC;
```

Apply adjustments via:

```bash
docker compose exec api python scripts/apply_corporate_actions.py --symbol IN_EQ_RELIANCE
```

After applying, data quality status updates and blocked signals are re-evaluated.

---

### 7. Disaster Recovery

#### Backup Location

All backups are stored in the `stockai-backups` MinIO bucket as compressed, encrypted `.sql.gz.enc` files.

#### Restore Procedure

1. Locate the latest validated backup in MinIO (`stockai-backups` bucket).
2. Decrypt the backup:

   ```bash
   openssl enc -d -aes-256-cbc -in backup.sql.gz.enc -out backup.sql.gz -k $BACKUP_ENCRYPTION_KEY
   ```

3. Restore to PostgreSQL:

   ```bash
   gunzip < backup.sql.gz | docker compose exec -T postgres psql -U stockai stockai
   ```

4. Run post-restore health check:

   ```bash
   curl http://localhost:8000/api/v1/system/health/deep
   ```

5. Run data integrity check:

   ```bash
   docker compose exec api python scripts/post_restore_integrity_check.py
   ```

6. Smoke test the dashboard by loading the Symbol Detail page for at least two symbols.
7. Record the restore event in the audit log.

#### DR Targets

| Target | Value |
|---|---|
| RPO (Recovery Point Objective) | 24 hours (daily backup) |
| RTO (Recovery Target Objective) | 4 hours |
| Backup frequency | Daily 03:00 UTC |
| Backup retention | 30 days |
| Monthly restore rehearsal | Required |

---

### 8. Security Protocols

#### Authentication

- The API uses token-based authentication with role-based access control.
- Roles: `admin`, `user`, `read_only`.
- Protected endpoints: manual ingestion triggers, setup recomputation, backtest execution, model training, model promotion, report generation.
- All authentication events (login, failure) are audit-logged.

#### Network Isolation

- Only the Frontend (3005) and API (8000) are exposed externally.
- PostgreSQL, Redis, MinIO, MLflow, and Flower are on the private Docker network only.
- Flower and MLflow require authentication.
- MinIO has no public buckets.

#### SSRF Protection

All news crawlers use:

- Domain allowlist.
- Blocked private IP ranges (RFC 1918, loopback, Docker internal, cloud metadata).
- Redirect limit.
- Response size limit.
- MIME type validation.
- All fetch attempts are logged.

#### Audit Logs

All of the following are recorded in the `audit_logs` table:

- Login events and authentication failures.
- Manual ingestion triggers.
- Manual setup recomputation.
- Manual backtest runs.
- Model retraining requests.
- Model promotion and rollback decisions.
- Signal generation.
- Backup and restore events.
- Admin configuration changes.

---

### 9. Model Lifecycle

#### Statuses

```
draft → training → candidate → approved → production → retired / rolled_back
```

#### Promotion Requirements

A model may only move to `production` when:

- Minimum sample size is satisfied.
- Profit factor is above threshold.
- Expectancy is positive.
- Max drawdown is acceptable.
- Walk-forward test passes.
- Out-of-sample performance is stable.
- Feature drift is within bounds.
- **Human reviewer has approved the promotion.**

#### Rolling Back a Model

```bash
curl -X POST http://localhost:8000/api/v1/models/{model_id}/rollback \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

Rollback is audit-logged automatically.

---

### 10. Troubleshooting Guide

| Issue | Potential Cause | Resolution |
|---|---|---|
| No signals generated | Data stale or quality failed | Check `data_quality_checks` table. Trigger manual backfill if needed. |
| Signals blocked with `adjustment_pending` | Corporate action not applied | Run `apply_corporate_actions.py` for the affected symbol. |
| Worker not processing tasks | Redis connection issue | `docker compose restart redis celery-worker` |
| Ingestion failed | Market closed or vendor down | Check market calendar. Check vendor status. Retry after close. |
| Model drift alert | Feature distribution shifted | Review drift scores in MLflow. Trigger retraining if needed. |
| Frontend 403 error | CORS or auth config | Check CORS allowlist in main.py. Verify token. |
| Backup failed | MinIO unavailable or disk full | Check MinIO status. Check disk usage. Review `maintenance` task logs. |
| News crawler blocked | SSRF or allowlist issue | Review fetch attempt logs. Verify domain is on allowlist. |
| Pattern not appearing on chart | Pattern in `forming` state | Pattern overlays show `confirmed` patterns only by default. Toggle `forming` in chart settings. |
| Setup rejected | RRR below threshold or checklist score too low | Review setup details. Check indicator and pattern evidence. |

---

### 11. Compliance and Content Policy

- StockAI stores only metadata (headline, URL, timestamp, event type, sentiment) for news unless a full-text license is held.
- Full article text is never stored without a documented content license.
- Users are linked to the original source for all news events.
- Official company pages and exchange filings are the primary trusted sources.
- Social media and unverified commentary are classified Tier 4 and disabled for signal generation by default.
- Real-time exchange data is not displayed without a valid real-time data license.
- All data source licenses are documented in the `data_source_audit` table with `license_type` and `allowed_usage` fields.

---

## Part 4: Architecture Traceability Matrix

### Source Inventory

Documentation inputs reviewed for this package:

- Root overview: `README.md`
- Project process and operations: `docs/PROJECT_PROCESS.md`, `docs/MAINTENANCE_MANUAL.md`, `docs/PLATFORM_AUDIT_LOG.md`
- Main spec and roadmap: `docs/FULL_TRADING_PLATFORM_SPECIFICATION.md`, `docs/TODO_CHECKLIST.md`
- Feature docs: `docs/features/01_INFRASTRUCTURE.md` through `docs/features/25_TRAINING_CACHE.md`
- Phase docs: `docs/phases/phase_01...md` through `docs/phases/phase_46...md`
- Verification docs: `docs/ml_model_verification_plan.md`, `docs/pattern_recognition_verification_plan.md`, `docs/FRONTEND_E2E_TEST_LOG.md`
- Technical references: `docs/stage_10_13_reference.md`, `docs/stage_14_reference.md`
- Existing architecture images: `architecture_diagram.png`, `architecture 2.png`

Implementation inputs reviewed:

- Runtime: `docker-compose.yml`, `Dockerfile`, `Dockerfile.worker`, `services/frontend/nginx.conf`
- API: `services/api/main.py`, `services/api/routers/*`
- Workers: `services/worker/celery_app.py`, `services/worker/tasks/*`
- Database: `market_ai/db/models.py`, `alembic/versions/*`
- Core packages: `market_ai/*`, `config/settings.py`
- Frontend: `services/frontend/index.html`, `services/frontend/app.js`, `services/frontend/style.css`
- Monitoring: `monitoring/prometheus.yml`, `monitoring/grafana/provisioning/*`
- Scripts and tests: `scripts/*`, `tests/unit/*`, `tests/integration/*`, `tests/integration_live/*`

---

### Feature Coverage

| Feature doc | Current implementation anchors | Covered in architecture package |
|---|---|---|
| `01_INFRASTRUCTURE.md` | `docker-compose.yml`, Dockerfiles, Nginx configs | Runtime architecture and container diagram |
| `02_ENVIRONMENT_SAFETY_GATES.md` | `config/settings.py`, `.env.example` | System boundary, safety, gap matrix |
| `03_AUTHENTICATION_RBAC.md` | `market_ai/security/auth.py`, `/api/v1/auth`, router dependencies | API surface and security |
| `04_MARKET_CALENDAR.md` | `market_ai/data/assets/exchange_calendar.py`, timezone normalizer | Core modules and ingestion/data quality flow |
| `05_DATA_INGESTION.md` | source router, ingest router, ingestion worker tasks | Market data ingestion flow |
| `06_DATA_QUALITY.md` | `market_ai/data/quality/*`, data quality checks table | Data quality flow and storage design |
| `07_CORPORATE_ACTIONS.md` | action tracker, adjustment engine, system action endpoints | Data quality and corporate actions flow |
| `08_TECHNICAL_INDICATORS.md` | `market_ai/features/technical.py`, indicator modules | Indicators/features flow |
| `09_DERIVED_FEATURES.md` | `feature_builder.py`, `feature_precalculator.py`, `features` table | Indicators/features flow and storage design |
| `10_CANDLESTICK_PATTERNS.md` | candlestick detector modules | Indicators/features/patterns flow |
| `11_CHART_PATTERNS.md` | swing, continuation, reversal, advanced pattern modules | Indicators/features/patterns flow |
| `12_TRADING_PLAYBOOKS.md` | `SetupEngine`, playbooks, setup validator | Setup, risk-reward, backtesting flow |
| `13_RISK_REWARD.md` | risk manager, profile engine, setup validator | Setup and paper-trading safety flows |
| `14_BACKTESTING.md` | setup tester, walk-forward engine, costs | Backtesting flow |
| `15_NEWS_EVENTS.md` | news processor, ingest news task, SSRF security | News and sentiment flow |
| `16_SENTIMENT_CLASSIFIER.md` | FinBERT analyser and classifier modules | News and sentiment flow |
| `17_SIGNAL_FUSION.md` | `SignalScoreEngine` | Signal generation flow |
| `18_SIGNAL_BUILDER.md` | `SignalBuilder`, signal contract, rejection rules | Signal generation flow |
| `19_ML_LIFECYCLE.md` | model modules, model router, training task, MLflow service | ML training and governance flow |
| `20_PAPER_TRADING_BOTS.md` | automation router, bot engine, paper trades router, auto trader task | Paper trading and automation flow |
| `21_REPORTS.md` | report generators, report router, MinIO config | Reports and notifications flow |
| `22_NOTIFICATIONS.md` | notifier module, Telegram/webhook settings | Reports and notifications flow |
| `23_FRONTEND_DASHBOARD.md` | static frontend files, Nginx reverse proxy | Frontend design and container diagram |
| `24_MONITORING_BACKUP_DR.md` | Prometheus, Grafana, system health, backup/restore scripts | Monitoring, backup, and DR flow |
| `25_TRAINING_CACHE.md` | training store/audit/repair modules, SQLite cache, scripts | ML training flow and storage design |

---

### Implementation Surface Matrix

| Surface | Current source of truth | Architecture coverage |
|---|---|---|
| Docker services | `docker-compose.yml` | `ARCHITECTURE_SYSTEM_DESIGN.md`, container diagram |
| API routers | `services/api/main.py`, `services/api/routers/*` | API surface section |
| Celery schedules | `services/worker/celery_app.py` | Background processing section |
| DB tables | `market_ai/db/models.py`, Alembic revisions | Data and storage design, storage diagram |
| Frontend views | `services/frontend/index.html`, `services/frontend/app.js` | Frontend design section |
| Safety gates | `config/settings.py`, signal/paper-trade/risk modules | System boundary, security, process flows |
| Monitoring | `services/api/main.py`, `monitoring/prometheus.yml`, Grafana provisioning | Monitoring flow |
| Backup/restore | `scripts/db_backup.py`, `scripts/db_restore.py`, maintenance docs | Monitoring, backup, and DR flow |
| Offline training cache | `stockai_training.db`, training store/audit/repair scripts | Data storage and ML training flow |
| Tests and quality gate | `tests/*`, `scripts/project_health.py`, `docs/PROJECT_PROCESS.md` | Local quality gate section |

---

### Known Documentation Mismatches and Gaps

| Area | Observed mismatch or gap | Treatment in recreated architecture |
|---|---|---|
| Future order placement | The future platform spec includes real order placement and advanced order types; current code hard-blocks real-money trading and auto-order submission | Documented as future gap, not current capability |
| Realtime/live data wording | Some docs use live/realtime language, but current architecture is mostly API pull, scheduled jobs, and paper automation | Described as research/paper-trading current state |
| Full trading terminal scope | Future spec includes options chain, market depth, OI analytics, mobile, desktop, community, and multi-device sync | Listed as future target outside current implementation |
| Observability maturity | Prometheus, Grafana, and deep health exist; production SLOs/alerts are not fully specified | Documented as basic operational monitoring |
| Runtime validation | Static code/config/docs were validated; no full Docker smoke test was required to resolve contradictions | Recorded as static validation depth |

---

### Diagrams

| Diagram source | Purpose |
|---|---|
| `docs/diagrams/container_architecture.mmd` | Docker/network/service architecture |
| `docs/diagrams/module_map.mmd` | Code module and subsystem map |
| `docs/diagrams/data_storage_map.mmd` | Database, cache, artifact, and training-cache map |
| `docs/diagrams/end_to_end_process_flows.mmd` | Major process flows from ingestion to reporting and paper trading |

---








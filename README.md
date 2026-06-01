# StockAI — Internal Market Research Platform

StockAI is an **internal technical-analysis and market research platform** for India equities, US equities, and indices. It is built for research, pattern detection, setup identification, and explainable signal generation.

**StockAI does not guarantee profits. StockAI does not provide personalized investment advice. StockAI does not execute live trades.**

All outputs are `research signals`, `setup candidates`, `watchlist` entries, and `backtested setups` intended for human review only.

## Enterprise Documentation Hub

- Project report (root): `project_report.md`
- Project report (docs mirror): `docs/project_report.md`
- Documentation baseline contract: `docs/ENTERPRISE_DOCUMENTATION_BASELINE.md`
- Architecture canonical source: `docs/ARCHITECTURE_SYSTEM_DESIGN.md`
- Process and release governance: `docs/PROJECT_PROCESS.md`
- Latest validated audit snapshot: `docs/PLATFORM_AUDIT_LOG.md`

---

## Core Workflow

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

**Single-Run Batch Pipeline Orchestration:** Processing across all stages is coordinated via a unified Celery batch pipeline (`PipelineOrchestrator`), tracking progress in `pipeline_runs` and `pipeline_asset_results`. Idempotency is enforced via input hashing (`input_hash`) and unique constraints. Downstream API/agent consumers read saved outputs by default, recomputing only when stale.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                          Docker Compose Stack                         │
│                                                                       │
│  PUBLIC NETWORK (frontend + API only)                                 │
│  ┌──────────────────┐    ┌─────────────────────────────────────────┐ │
│  │  Frontend        │    │  FastAPI  (:8000)                        │ │
│  │  Dashboard :3005 │───▶│  /assets /ingest /features /indicators  │ │
│  └──────────────────┘    │  /patterns /setups /signals /backtest   │ │
│                           │  /news /reports /audit /system          │ │
│                           └──────────────────┬──────────────────────┘ │
│                                              │                        │
│  PRIVATE NETWORK                             │                        │
│  ┌──────────────┐   ┌───────────────┐   ┌──▼────────────────────┐   │
│  │ Celery Beat  │──▶│ Celery Worker │──▶│ Licensed Data Sources │   │
│  │ (scheduler)  │   │ (tasks)       │   │ NSE/BSE EOD, yfinance │   │
│  └──────────────┘   └───────┬───────┘   │ CCXT, CoinGecko       │   │
│                              │           └───────────────────────┘   │
│  ┌───────────────────────────▼──────────────────────────────────┐    │
│  │          PostgreSQL + TimescaleDB  (:5432)                    │    │
│  │  market_data · data_quality_checks · corporate_actions        │    │
│  │  technical_indicators · pattern_events · trading_setups       │    │
│  │  signals · backtest_runs · news_events · audit_logs           │    │
│  └──────────────────────────────────────────────────────────────┘    │
│                                                                       │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌────────────┐  │
│  │ Redis :6379  │ │ MinIO :9000  │ │ MLflow :5001 │ │ Flower     │  │
│  │ (broker)     │ │ (reports +   │ │ (model       │ │ :5555      │  │
│  │              │ │  backups +   │ │  tracking)   │ │ (Celery    │  │
│  │              │ │  artifacts)  │ │              │ │  monitor)  │  │
│  └──────────────┘ └──────────────┘ └──────────────┘ └────────────┘  │
│                                                                       │
│  ┌──────────────┐ ┌──────────────┐                                   │
│  │ Prometheus   │ │ Grafana      │                                   │
│  │ :9090        │ │ :3002        │                                   │
│  └──────────────┘ └──────────────┘                                   │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Clean Architecture Layers

| # | Layer | Description |
|---|---|---|
| 1 | Licensed Market Data | EOD and licensed feeds only. No unlicensed redistribution. |
| 2 | Market Calendar + Corporate Actions | Holiday-aware ingestion, split/bonus/dividend adjustment. |
| 3 | Data Quality Engine | Validates OHLCV completeness, detects anomalies, blocks bad data. |
| 4 | Technical Indicator Engine | SMA, EMA, Bollinger, RSI, MACD, Aroon, Stochastic, OBV, ADX, CCI. |
| 5 | Pattern Recognition Engine | Chart patterns (Double Top/Bottom, Flags, Triangles) + candlestick patterns. |
| 6 | Trading Setup Playbook Engine | Anish Singh Thakur-style 8-point checklist, Power of Stocks setups. |
| 7 | Risk-Reward Engine | Entry, stop loss, targets, RRR validation per setup. |
| 8 | Backtesting Engine | Walk-forward, bias controls, cost/slippage model, setup promotion. |
| 9 | News + Official Event Engine | Source-tiered news, SSRF protection, event classification, chart markers. |
| 10 | ML Ranking Engine | MLflow-tracked models, versioned features, manual approval before production. |
| 11 | Explainable Signal Engine | Every signal includes complete evidence trail and rejection reason. |
| 12 | Trading Chart Visualization | Candlestick chart, indicator overlays, pattern overlays, news markers, setup cards. |
| 13 | Dashboard + Daily Reports | Per-page research views, sector heatmaps, daily intelligence reports. |
| 14 | Monitoring + Audit + Backup + DR | Prometheus metrics, alerting, encrypted backups, DR runbook. |

---

## Implementation Phases

| Phase | Description | Status |
|---|---|---|
| 1 | Infrastructure Foundation | ✅ Complete |
| 2 | Data Foundation | ✅ Complete |
| 3 | Technical Indicators | ✅ Complete |
| 4 | Patterns and Candlesticks | ✅ Complete |
| 5 | Trading Setup Playbooks | ✅ Complete |
| 6 | Backtesting | ✅ Complete |
| 7 | News and Official Events | ✅ Complete |
| 8 | Signal Generation | ✅ Complete |
| 9 | ML Ranking | ✅ Complete |
| 10 | Reports, Monitoring, DR | ✅ Complete |
| 11 | Real-Time Notification & Alerts | ✅ Complete |
| 12 | End-to-End Latency Benchmarks | ✅ Complete |
| 13 | Offline Model Training Cache | ✅ Complete |
| 14 | Offline Training Cache Audit & Readiness Gate | ✅ Complete |
| 15 | Training Cache Canonicalization & Repair | ✅ Complete |

See [task.md](file:///C:/Users/Abhis/.gemini/antigravity/brain/0700a074-2b06-42ad-a1b7-d0d570a82335/task.md) for the full granular checklist, or review the comprehensive [Stage 10-13 Technical Reference Manual](file:///d:/Stock%20Market/docs/stage_10_13_reference.md) and [Stage 14 Training Cache Audit Reference](file:///d:/Stock%20Market/docs/stage_14_reference.md).
See `docs/TODO_CHECKLIST.md` for the full granular checklist, or review `docs/stage_10_13_reference.md` and `docs/stage_14_reference.md` for implementation references.



---

## Quick Start

```bash
# 1. Copy and populate the environment file
cp .env.example .env

# 2. Start all services
docker compose up --build -d

# 3. Run the Alembic migration (creates all tables)
docker compose exec api alembic upgrade head

# 4. Seed the asset registry
docker compose exec api python scripts/seed_assets.py

# 5. Backfill 1 year of historical data (takes a few minutes)
docker compose exec api python scripts/backfill_ohlcv.py --asset-type equity_us --days 365
docker compose exec api python scripts/backfill_ohlcv.py --asset-type equity_india --days 365
docker compose exec api python scripts/backfill_ohlcv.py --asset-type crypto --days 365
docker compose exec api python scripts/backfill_ohlcv.py --asset-type index --days 365

# 6. Build offline model training cache database (all timeframes: 5m to 1mo)
python scripts/download_training_data.py --symbols "^NSEI,AAPL,TCS.NS" --timeframes "5m,15m,1h,4h,1d,1wk,1mo" --days 30

# 7. Audit cache readiness before training
python scripts/audit_training_cache.py --symbols "^NSEI,AAPL,TCS.NS" --timeframes "1h,4h,1d" --min-rows 50 --max-stale-days 7 --fail-on-blocked

# 8. Repair duplicate timeframe buckets if the audit reports them
python scripts/repair_training_cache.py --symbols "^NSEI,AAPL,TCS.NS" --timeframes "1d" --apply
```

### Service URLs

| Service | URL | Purpose / Notes |
|---|---|---|
| API + Swagger | [http://localhost:8000/docs](http://localhost:8000/docs) | FastAPI REST API & Swagger UI |
| Frontend Dashboard | [http://localhost:3005](http://localhost:3005) | Public-facing Vanilla JS/CSS Dashboard |
| Grafana | [http://localhost:3002](http://localhost:3002) | Private — Operational monitoring dashboards |
| MLflow | [http://localhost:5001](http://localhost:5001) | Private — Model registry and experiment tracking |
| MinIO Console | [http://localhost:9001](http://localhost:9001) | Private — S3 artifact console |
| Flower | [http://localhost:5555](http://localhost:5555) | Private — Celery worker task dashboard |
| Prometheus | [http://localhost:9090](http://localhost:9090) | Private — Raw scraper metric metrics |

---

## Environment Variables

Copy `.env.example` to `.env` and fill in the required values. Do not commit `.env` to version control.

### Core Configuration

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `local` | Environment name (`local`, `staging`, `prod`) |
| `POSTGRES_USER` | `stockai` | PostgreSQL username |
| `POSTGRES_PASSWORD` | `stockai` | PostgreSQL password |
| `POSTGRES_DB` | `stockai` | PostgreSQL database name |
| `POSTGRES_HOST` | `postgres` | PostgreSQL host |
| `POSTGRES_PORT` | `5432` | PostgreSQL port |
| `REDIS_HOST` | `redis` | Redis host |
| `REDIS_PORT` | `6379` | Redis port |
| `MINIO_ENDPOINT` | `minio:9000` | MinIO endpoint |
| `MINIO_ACCESS_KEY` | `minio` | MinIO access key |
| `MINIO_SECRET_KEY` | `minio123` | MinIO secret key |
| `MINIO_BUCKET` | `stockai-artifacts` | Artifact bucket name |
| `MLFLOW_TRACKING_URI` | `http://mlflow:5000` | MLflow tracking server |

### MVP Safety Gates (Do Not Change Without Review)

| Variable | Default | Purpose |
|---|---|---|
| `ENABLE_LIVE_TRADING` | `false` | Must remain false in MVP — enables non-HOLD signals |
| `ENABLE_PAPER_TRADING` | `true` | Enable paper trading simulation |
| `ENABLE_REAL_MONEY_TRADING` | `false` | Fail-closed by default; requires live trading, kill switch release, environment confirmation, and a broker adapter setting |
| `LIVE_TRADING_ENVIRONMENT_CONFIRMED` | `false` | Must be explicitly true before real-money trading can boot |
| `LIVE_TRADING_KILL_SWITCH` | `true` | Must be false before real-money trading or auto-order routing can boot |
| `LIVE_BROKER_ADAPTER` | `none` | Broker adapter selector; Phase 7 provides the adapter boundary only, no concrete broker submission |

### Optional Third-Party API Keys

| Variable | Purpose |
|---|---|
| `ALPHA_VANTAGE_API_KEY` | Macro data enrichment |
| `FRED_API_KEY` | Federal Reserve economic data |
| `COINGECKO_API_KEY` | Higher rate limits for CoinGecko |
| `ANGEL_CLIENT_ID` | Angel One SmartAPI broker client ID |
| `ANGEL_API_KEY` | Angel One SmartAPI key |
| `ANGEL_TOTP_SECRET` | Angel One TOTP secret |
| `ZERODHA_API_KEY` | Zerodha Kite Connect key |
| `ZERODHA_API_SECRET` | Zerodha API secret |
| `ZERODHA_ACCESS_TOKEN` | Zerodha access token (refresh daily) |

---

## API Reference

Base URL: `http://localhost:8000/api/v1`

### Assets & Data Ingestion

| Method | Path | Description |
|---|---|---|
| `POST` | `/assets/register` | Register a new asset in the registry |
| `GET` | `/assets/search` | Search registered assets (by display symbol, internal, etc.) |
| `GET` | `/assets/{internal_symbol}` | Get a single asset's registry record |
| `GET` | `/assets/{symbol}/ohlcv` | Get historical OHLCV data formatted for charts |
| `POST` | `/ingest/us/equities` | Trigger US equity OHLCV ingestion |
| `POST` | `/ingest/india/equities` | Trigger India equity OHLCV ingestion |
| `POST` | `/ingest/crypto` | Trigger crypto OHLCV ingestion |
| `POST` | `/ingest/backfill` | Trigger manual backfill with date range |
| `GET` | `/ingest/ohlcv/{internal_symbol}` | Query stored OHLCV bars (descending) |

### Features, Indicators, and Predictions

| Method | Path | Description |
|---|---|---|
| `POST` | `/features/build` | Trigger feature computation and persistence for a symbol |
| `GET` | `/features/{internal_symbol}` | Get latest wide feature row for a symbol |
| `GET` | `/features/{internal_symbol}/history` | Get time-series values for a single specific feature (e.g., `rsi_14`) |
| `GET` | `/patterns/{internal_symbol}` | Active chart and candlestick patterns |
| `GET` | `/patterns/{internal_symbol}/history` | Pattern event history |
| `GET` | `/predictions/{internal_symbol}` | Query recent prediction rows for a symbol |
| `GET` | `/predictions/{internal_symbol}/latest` | Get the single latest prediction row for a symbol |

### Reasoning, Setups, and Backtesting

| Method | Path | Description |
|---|---|---|
| `POST` | `/reasoning/decision` | Run full decision pipeline for a symbol |
| `POST` | `/reasoning/decision/agentic` | Run advanced LangGraph multi-agent reasoning workflow |
| `POST` | `/reasoning/crypto/market-state` | Crypto-specific market context (BTC dominance, volatility) |
| `POST` | `/reasoning/india/market-state` | Indian equity-specific market context (NSE indices, sector trends) |
| `GET` | `/setups/{internal_symbol}` | Active setups with RRR and checklist scores |
| `POST` | `/setups/recompute` | Manually trigger setup recomputation (requires auth) |
| `POST` | `/backtest/run` | Run walk-forward backtesting and return performance metrics |
| `GET` | `/backtest/{run_id}` | Get backtest results |

### News, Reports, Audit, and System

| Method | Path | Description |
|---|---|---|
| `GET` | `/news/{internal_symbol}` | News events mapped to symbol |
| `GET` | `/news/{internal_symbol}/official` | Official company filings and announcements only |
| `GET` | `/portfolio/summary` | Get market pulse index (0-100) and watchlist signal aggregation |
| `GET` | `/audit/data-sources` | Query recent data source ingestion and drift check audit rows |
| `GET` | `/audit/data-sources/{internal_symbol}` | Query audit logs for a specific asset |
| `GET` | `/audit/signals` | Query recent generated AI signals across the platform |
| `GET` | `/health` | Quick health check |
| `GET` | `/system/health/deep` | Perform a deep ping of TimescaleDB, Redis, and MinIO with latency info |
| `GET` | `/system/info` | Return app environment, name, and safety gates statuses |
| `GET` | `/metrics` | Prometheus metrics scrape target |

---

## Celery Beat Schedule

Scheduled tasks run automatically when the `celery-beat` scheduler is active:

| Task | Schedule | Purpose |
|---|---|---|
| `ingest-us-equities-daily` | Mon–Fri 21:00 UTC | After NYSE close |
| `ingest-india-equities-daily` | Mon–Fri 10:30 UTC | After NSE close (4pm IST) |
| `validate-india-eod-daily` | Mon–Fri 11:30 UTC | Cross-check vs BSE bhavcopy |
| `ingest-crypto-4h` | Every 4 hours | 24/7 crypto ingestion |
| `check-feature-drift-daily` | Daily 02:00 UTC | PSI drift check across all assets |
| `database-backup-daily` | Daily 03:00 UTC | Backup TimescaleDB to MinIO ([db_backup.py](file:///d:/Stock%20Market/scripts/db_backup.py)) |
| `model-retraining-weekly` | Sunday 04:00 UTC | Weekly model retraining HPO (30 trials, 5 splits) |
| `generate-daily-report` | Daily 06:00 UTC | Daily market intelligence report generation |

---

## Market Coverage & Supported Assets (35 total)

- **US Equities (9):** AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, SPY, QQQ
- **Indian Equities (10):** RELIANCE, TCS, INFY, HDFCBANK, ICICIBANK, SBIN, LT, BHARTIARTL, AXISBANK, ITC
- **Indian Indices (3):** NIFTY 50, NIFTY BANK, SENSEX
- **Global Indices (5):** S&P 500, Nikkei 225, FTSE 100, DAX, Hang Seng
- **Crypto (8):** BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT, ADA/USDT, DOGE/USDT, MATIC/USDT

---

## Safety and Compliance Guardrails

- **Fail-Closed Broker Boundary**: A live adapter boundary exists (`market_ai/execution/broker_adapter.py`), but **no concrete broker implementation is wired**. Every order submission path returns `DisabledBrokerAdapter` unconditionally. Zerodha, Angel One, and all other brokers are intentionally disabled for MVP. Setting `ENABLE_REAL_MONEY_TRADING=true` has no effect until a concrete adapter is implemented.
- **Fail-Closed Safe Gates**: `ENABLE_REAL_MONEY_TRADING` is guarded by kill-switch, bot-lock, and environment confirmation checks. Kill-switch and bot-lock state is currently in-process memory and must be migrated to persistent storage before multi-instance deployment.
- **Risk-to-Reward Constraint**: For any trade candidate, if the stop loss is set to $S$ points, the expected profit target must be at least 20–30% larger than the stop loss (i.e., a reward‑to‑risk ratio of at least 1.4:1 to 1.6:1).
- **Compliance Rules**: No full article text is stored from news sources without a documented license; only essential metadata and headlines are ingested.
- **Known Limitations**: See [Remaining.md](Remaining.md) for a full inventory of mock data, stub implementations, incomplete features, and technical debt tracked for resolution.

---

## Project Directory Map

For a complete, hyperlinked index of every source file, test module, and configuration script within this repository, see the [PROJECT_DIRECTORY_MAP.md](file:///d:/Stock%20Market/docs/PROJECT_DIRECTORY_MAP.md) documentation.

## Architecture Package

The current-state architecture package consolidates the implemented system design, end-to-end process flows, documentation/code traceability, and Mermaid diagram sources:

- [ARCHITECTURE_SYSTEM_DESIGN.md](file:///d:/Stock%20Market/docs/ARCHITECTURE_SYSTEM_DESIGN.md)
- [PROCESS_FLOWS.md](file:///d:/Stock%20Market/docs/PROCESS_FLOWS.md)
- [ARCHITECTURE_TRACEABILITY.md](file:///d:/Stock%20Market/docs/ARCHITECTURE_TRACEABILITY.md)
- [docs/diagrams](file:///d:/Stock%20Market/docs/diagrams)

---

## Development & Local Testing

```bash
# Install development tooling
python -m pip install -r requirements-dev.txt

# Preferred local quality gate (Ruff, unit tests, safety checks, cache repair + audit)
python scripts/project_health.py --scope quick

# Machine-readable gate report
python scripts/project_health.py --scope quick --json

# Full Docker-backed release gate
python scripts/project_health.py --scope full

# Seed the asset registry locally (requires running PostgreSQL)
python scripts/seed_assets.py --dry-run      # preview database seeding
python scripts/seed_assets.py                # write asset records to DB

# Run manual EOD backfill for specific symbols
python scripts/backfill_ohlcv.py --symbols US_EQ_AAPL,CRYPTO_BTC_USDT --days 90
```

See [PROJECT_PROCESS.md](file:///d:/Stock%20Market/docs/PROJECT_PROCESS.md) for the Definition of Done, change tiers, release checklist, and rollback expectations.

---

## Technical Debt & Remaining Work

A full audit of mock data, stub implementations, incomplete features, and doc-code mismatches is maintained in [Remaining.md](Remaining.md). Key highlights:

- **Mock/Synthetic Data**: Training OHLCV is generated with seeded `np.random` — not real market data.
- **Stub Broker Adapter**: No live broker is wired; all order paths return `DisabledBrokerAdapter`.
- **Dev Auth Bypass**: `app_env=development` returns a hardcoded `id=1` admin user — RBAC is not testable in dev.
- **In-Memory Safety State**: Kill-switch and bot-lock are process-local; lost on restart.
- **Deep Learning Models**: All PyTorch models (ANN, LSTM, CNN, Transformer, CNN-LSTM) are disabled by default.
- **Angel SmartAPI**: Hardcoded `"PLACEHOLDER_PIN"` prevents any session from being established.
- **Paper Trading Daily P&L**: Cumulative P&L used instead of current-day P&L for drawdown checks.


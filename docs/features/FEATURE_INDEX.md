# StockAI Platform — Complete Feature Documentation Index

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


**Platform Version:** MVP (Stages 1–15 Complete)
**Classification:** Internal Research Platform
**Last Updated:** 2026-05-16

---

## Platform Overview

StockAI is an internal technical-analysis and market research platform for India equities, US equities, and indices. The platform covers the full research pipeline from raw market data ingestion through explainable signal generation.

```
Market Data → Data Quality → Technical Indicators → Chart / Candlestick Patterns
→ Trading Setup Playbooks → News + Official Events → Backtesting
→ ML Ranking → Explainable Research Signals → Charts + Reports
→ Monitoring + Audit + DR
```

---

## Feature Documentation

| # | Feature | Description | Document |
|---|---|---|---|
| 01 | [Infrastructure & Docker Stack](01_INFRASTRUCTURE.md) | Containerized microservices stack with public/private network segregation | [View](01_INFRASTRUCTURE.md) |
| 02 | [Environment & Safety Gates](02_ENVIRONMENT_SAFETY_GATES.md) | Pydantic-validated configuration with hard-coded safety blocks | [View](02_ENVIRONMENT_SAFETY_GATES.md) |
| 03 | [Authentication & RBAC](03_AUTHENTICATION_RBAC.md) | JWT token authentication with role-based access control | [View](03_AUTHENTICATION_RBAC.md) |
| 04 | [Market Calendar Engine](04_MARKET_CALENDAR.md) | Holiday-aware scheduling for NSE, BSE, NYSE, and NASDAQ | [View](04_MARKET_CALENDAR.md) |
| 05 | [Market Data Ingestion Pipeline](05_DATA_INGESTION.md) | EOD and backfill OHLCV ingestion via yfinance, CCXT, and CoinGecko | [View](05_DATA_INGESTION.md) |
| 06 | [Data Quality Engine](06_DATA_QUALITY.md) | Multi-level OHLCV validation with signal-blocking rules | [View](06_DATA_QUALITY.md) |
| 07 | [Corporate Actions Tracker](07_CORPORATE_ACTIONS.md) | Split, bonus, dividend detection and backward price adjustment | [View](07_CORPORATE_ACTIONS.md) |
| 08 | [Technical Indicator Engine](08_TECHNICAL_INDICATORS.md) | SMA, EMA, Bollinger, RSI, MACD, Aroon, Stochastic, OBV, ADX, CCI | [View](08_TECHNICAL_INDICATORS.md) |
| 09 | [Derived Features & Pre-Calculator](09_DERIVED_FEATURES.md) | Distance-from-MA, spread, zone, and expansion state features | [View](09_DERIVED_FEATURES.md) |
| 10 | [Candlestick Pattern Engine](10_CANDLESTICK_PATTERNS.md) | Single, two-candle, and three-candle pattern detection | [View](10_CANDLESTICK_PATTERNS.md) |
| 11 | [Chart Pattern Recognition Engine](11_CHART_PATTERNS.md) | Geometric patterns: Double Top/Bottom, H&S, Flags, Triangles, Wedges | [View](11_CHART_PATTERNS.md) |
| 12 | [Trading Setup Playbook Engine](12_TRADING_PLAYBOOKS.md) | Anish Singh Thakur 8-point checklist and Power of Stocks setups | [View](12_TRADING_PLAYBOOKS.md) |
| 13 | [Risk-Reward Calculation Engine](13_RISK_REWARD.md) | Entry, stop-loss, targets, RRR validation, and position sizing | [View](13_RISK_REWARD.md) |
| 14 | [Backtesting & Walk-Forward Engine](14_BACKTESTING.md) | Walk-forward validation with cost models and promotion rules | [View](14_BACKTESTING.md) |
| 15 | [News & Event Processing Engine](15_NEWS_EVENTS.md) | SSRF-protected RSS crawling, deduplication, and symbol mapping | [View](15_NEWS_EVENTS.md) |
| 16 | [LLM Sentiment & Impact Classifier](16_SENTIMENT_CLASSIFIER.md) | Rule-based + Ollama LLM sentiment, event type, and impact classification | [View](16_SENTIMENT_CLASSIFIER.md) |
| 17 | [Signal Score Fusion Engine](17_SIGNAL_FUSION.md) | Weighted composite scoring: Technical 70%, Sentiment 20%, Backtest 10% | [View](17_SIGNAL_FUSION.md) |
| 18 | [Explainable Signal Builder](18_SIGNAL_BUILDER.md) | Human-readable evidence trails for every research signal | [View](18_SIGNAL_BUILDER.md) |
| 19 | [ML Model Lifecycle & Governance](19_ML_LIFECYCLE.md) | MLflow-tracked models with champion-challenger governance | [View](19_ML_LIFECYCLE.md) |
| 20 | [Paper Trading & Automation Bots](20_PAPER_TRADING_BOTS.md) | Virtual trading, bot framework, and rule-based automation | [View](20_PAPER_TRADING_BOTS.md) |
| 21 | [Daily Intelligence Reports](21_REPORTS.md) | Automated market intelligence reports with chart snapshots | [View](21_REPORTS.md) |
| 22 | [Notifications & Webhooks](22_NOTIFICATIONS.md) | Telegram alerts and async webhook dispatching with retry | [View](22_NOTIFICATIONS.md) |
| 23 | [Frontend Dashboard](23_FRONTEND_DASHBOARD.md) | Glassmorphic Vanilla JS/CSS dashboard with interactive charts | [View](23_FRONTEND_DASHBOARD.md) |
| 24 | [Monitoring, Backup & DR](24_MONITORING_BACKUP_DR.md) | Prometheus metrics, encrypted backups, and disaster recovery | [View](24_MONITORING_BACKUP_DR.md) |
| 25 | [Offline Training Cache System](25_TRAINING_CACHE.md) | SQLite-based offline model training data vault with audit | [View](25_TRAINING_CACHE.md) |

---

## Architecture Reference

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
│  └──────────────────────────────────────────────────────────────┘    │
│                                                                       │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌────────────┐  │
│  │ Redis :6379  │ │ MinIO :9000  │ │ MLflow :5001 │ │ Flower     │  │
│  │ (broker)     │ │ (artifacts)  │ │ (tracking)   │ │ :5555      │  │
│  └──────────────┘ └──────────────┘ └──────────────┘ └────────────┘  │
│                                                                       │
│  ┌──────────────┐ ┌──────────────┐                                   │
│  │ Prometheus   │ │ Grafana      │                                   │
│  │ :9090        │ │ :3002        │                                   │
│  └──────────────┘ └──────────────┘                                   │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Quick Links

- **Current Architecture Package:** [System Design](../ARCHITECTURE_SYSTEM_DESIGN.md) | [Process Flows](../PROCESS_FLOWS.md) | [Traceability Matrix](../ARCHITECTURE_TRACEABILITY.md) | [Diagram Sources](../diagrams)
- **API Swagger:** http://localhost:8000/docs
- **Dashboard:** http://localhost:3005
- **Grafana:** http://localhost:3002
- **MLflow:** http://localhost:5001
- **Flower:** http://localhost:5555

---

*StockAI — Internal Market Research Platform. For research use only.*

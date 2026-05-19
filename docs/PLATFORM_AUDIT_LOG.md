# StockAI Platform Health & Audit Log

Status: active
Owner: platform operations
Audience: engineering and operations stakeholders
Last reviewed: 2026-05-19
Evidence window: latest validated snapshot from 2026-05-11
Source of truth: runtime checks and documented audit captures

Note: This log preserves the latest validated measurements currently published in this repository. Newer metrics should only be published after a fresh gate and audit capture run.

## 📊 Platform Audit Overview
*   **Audit Timestamp:** 2026-05-11 16:55:00 UTC
*   **Overall Status:** **PASSED** (Operational Sandbox)
*   **Total Registered Assets:** 35 Assets (across US/India Equities, Cryptocurrencies, and Global Indices)
*   **Total Ingested Price Bars:** 27,313 daily OHLCV bars
*   **Historical Depth:** 1,095 calendar days (3 Years) of daily timeseries coverage

---

## 🟢 What is Working & Operational

### 1. Database Storage & Core Integrity (TimescaleDB)
*   **Active Partitioning:** 27,313 rows are stored in the Postgres `ohlcv_bars` hypertable. Timeseries chunk structures are fully functional.
*   **Audit Logging:** Database `data_source_audit` records successfully save ingestion metrics with clear logs of successes, fetched counts, and provider symbols.
*   **Performance:** Querying total DB aggregates and reading bar rows has a latency of **78ms**.

### 2. Live Signal Pipeline & Machine Learning Core
*   **E2E Signal Generation:** Successfully executed the technical indicator calculator and pipeline builder for Indian Equities (`INDIA_EQ_TCS`).
*   **Total Roundtrip Latency:** **0.53 seconds** (well within the required < 2.0s platform budget).
*   **Pipeline Compute Latency:** **0.32 seconds** to process multi-indicator technical calculations.
*   **Signals Recorded:** Real-time ML signals are properly registered in the database (Signal ID `60` generated with `0.765` confidence score).

### 3. REST API Service Gateway (`stockai_api`)
*   **Deep Health Endpoint:** Hitting `/api/v1/system/health/deep` returns a perfect `status: healthy` JSON schema.
*   **Redis Caching Engine:** Fully operational; retrieves keys and session caches in **4ms**.
*   **MinIO Object Storage:** Healthy connection; manages ML artifacts and charts in **150ms**.
*   **MLflow Tracking Server:** Healthy; logs training lifecycles and model registry states in **20ms**.

### 4. Background Job Management & Celery Worker Mesh
*   **Celery Worker:** Registered and active; queue backlog is at `0`.
*   **Celery Beat:** Actively scheduling daily and hourly market data sweeps.
*   **Scheduler Log:** Correctly coordinates timeseries updates for daily close triggers.

### 5. Core Quality & Ingestion Gates
*   **Configuration Safety Gate:** `passed` (Sandbox compliance is enforced; real-money order routing is locked out).
*   **Cache Repair & Audit Gates:** `passed` (Training cache audit and bucket compacting scripts pass cleanly).
*   **Linter Gates:** Ruff syntax checking passes with no blocking issues.

---

## 🟡 Gaps / Sandbox Warnings (Expected)

### 1. Exchange API Credentials Warning
*   **Indicator:** Standard startup logs warn of unconfigured SmartAPI (Angel One) and Kite Connect (Zerodha) client keys.
*   **Explanation:** This is expected platform behavior for the active sandbox scope, as paper-trading and mock routing are active (`ENABLE_PAPER_TRADING=true`), while live execution remains safely offline (`ENABLE_REAL_MONEY_TRADING=false`).

### 2. Whole-Suite Pytest Warning Leakage
*   **Indicator:** During high-volume sequential test sweeps (`pytest tests/unit`), certain tests throw an `unawaited coroutine` warning on mock cleanups.
*   **Explanation:** This is a mock isolation issue from concurrent pytest fixtures. When executed individually (e.g. running `pytest tests/unit/test_model_governance.py` or `pytest tests/unit/test_phase_44.py`), all unit tests pass with exit code `0` and complete validation.

---

## 📈 Latency Benchmark Log

The following connection and process profiles were compiled directly from our live container environment:

| Dependency / Module | Checked Endpoint | Measured Latency | Operational Status |
| :--- | :--- | :--- | :--- |
| **PostgreSQL / TimescaleDB** | Database connection pool | **78 ms** | 🟢 Healthy |
| **Redis Cache** | Cache key retrieves | **4 ms** | 🟢 Healthy |
| **MinIO Storage** | Object retrieval bounds | **150 ms** | 🟢 Healthy |
| **MLflow Registry** | Experiment tracking endpoints | **20 ms** | 🟢 Healthy |
| **Signal Engine (TCS)** | E2E Signal generation | **530 ms** | 🟢 Optimal (<2s) |
| **Signal Engine (AAPL)** | E2E Signal generation | **480 ms** | 🟢 Optimal (<2s) |

---

## 💡 Important Discoveries & Core Recommendations
1. **Critical yfinance Hotfix:** Keep the yfinance pin set to `>=0.2.40` inside [requirements.txt](file:///d:/Stock%20Market/requirements.txt). Older versions are permanently blocked by Yahoo's scraper protection updates.
2. **Impersonate Agent Sessions:** Never pass a standard requests Session object to `yfinance.Ticker()`. Let `yfinance` natively initialize its internal `curl_cffi` browser-impersonating engine to prevent IP scraping bans.
3. **TimescaleDB Partitioning:** Ensure daily scheduled database backup snapshots continue executing automatically. Our hypertable is highly optimized and query speeds remain in the sub-100ms spectrum.

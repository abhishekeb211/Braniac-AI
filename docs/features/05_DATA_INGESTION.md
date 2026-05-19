# Feature 05: Market Data Ingestion Pipeline (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Market Data Ingestion Pipeline is responsible for fetching, validating, and storing OHLCV (Open, High, Low, Close, Volume) price data for all 35 supported assets. It supports **scheduled EOD ingestion** via Celery Beat, **manual backfill** via CLI scripts and API endpoints, and **multi-market coverage** across US equities, Indian equities, global indices, and cryptocurrencies.

Data is sourced from **yfinance** (equities/indices), **CCXT** (crypto), and **CoinGecko** (crypto metadata). All ingestion events are audit-logged with provenance tracking.

---

## Architecture & Data Flow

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

## Detailed Configuration Specifications

### Data Source Mappings

| Asset Type | Primary Source | Fallback Source | Rate Limit Handling |
|---|---|---|---|
| `equity_us` | `yfinance` | AlphaVantage | Exponential backoff, max 3 retries |
| `equity_india`| `yfinance` (.NS) | Bhavcopy parsing | Batch processing (1 call for 10 tickers) |
| `index` | `yfinance` | None | Strict timezone alignment |
| `crypto` | `ccxt` (Binance) | CoinGecko | Built-in CCXT rate limiter `enableRateLimit=True` |

### Database Schema Details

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

## Code-Level Implementation Details

### Source File: `market_ai/data/sources/yahoo_client.py`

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

## API & Data Contracts

### Request: `POST /api/v1/ingest/backfill`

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

### Response: Success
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

## UI / UX Design Specifications

### Asset Registry & Data Status View (`#registryView`)

Data ingestion status must be highly visible to administrators.

### Design Tokens

| Component | Style |
|---|---|
| Progress Bar | `--bar-bg: #1e293b; --bar-fill: #3b82f6` (Smooth transition width) |
| Sync Badge (Stale) | `background: rgba(239, 68, 68, 0.2); color: #ef4444` |
| Sync Badge (Fresh) | `background: rgba(16, 185, 129, 0.2); color: #10b981` |

### User Interaction Flow: Manual Backfill

1. **Action:** User clicks "Force Sync" on the AAPL row in the registry table.
2. **Confirmation:** A small modal asks, "Backfill how many days?" (Default: 30, Input: Number).
3. **Loading State:** The "Force Sync" button turns into a mini loading bar. A toast appears: "Ingestion started for US_EQ_AAPL in background worker."
4. **Completion:** The row pulses green (`animation: pulseGreen 1s ease`), and the "Last Synced" timestamp updates to "Just now."

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Data Deduplication Cost:** Currently, the code relies on the database `UNIQUE` constraint to reject duplicates during bulk inserts. While safe, this causes PostgreSQL constraint violation noise in the logs and is slightly inefficient. **Improvement:** Implement an `upsert` mechanism using `ON CONFLICT DO NOTHING` explicitly, or pre-query the max timestamp for the symbol and only fetch `start_date = max_timestamp` to reduce network payload from the data vendor.
2. **Vendor Dependency:** `yfinance` is prone to sudden breakages when Yahoo changes their API. **Improvement:** Abstract the fetcher into an Interface (`IDataProvider`) and implement secondary providers (AlphaVantage, Polygon.io) that the pipeline automatically falls back to if the primary raises `ConnectionError`.

### UI/UX Roadmap

1. **Ingestion Heatmap:** Add a GitHub-style activity heatmap showing ingestion success/failure rates over the last 30 days per asset class, allowing admins to spot chronic vendor instability at a glance.

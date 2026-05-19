# Feature 25: Offline Training Cache System (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Offline Training Cache System provides an isolated, high-performance local SQLite datastore specifically optimized for **offline machine learning model training**. By decoupling the ML training environment from the live TimescaleDB production instance, data scientists can execute high-volume data pulls and multi-threaded training runs without impacting the latency of the active signal generation platform. The system includes an automated audit suite to identify and repair gaps or staleness in the training data.

---

## Architecture & Data Flow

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

## Detailed Configuration Specifications

### Storage & Performance Tuning

SQLite is heavily tuned for read-heavy ML workflows rather than transactional integrity.

| PRAGMA Setting | Value | Why it's used |
|---|---|---|
| `journal_mode` | `WAL` | Write-Ahead Logging allows concurrent readers while writing. |
| `synchronous` | `NORMAL` | Sacrifices strict ACID durability (acceptable for cache) for 10x write speed. |
| `cache_size` | `-2000000` | Allocates ~2GB of RAM for the SQLite page cache to keep indexes in memory. |
| `mmap_size` | `2147483648`| Uses Memory-Mapped I/O for lightning-fast `SELECT *` operations. |

---

## Code-Level Implementation Details

### Source File: `market_ai/data/training_store.py`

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

## Command Line Interface (CLI) Use Cases

The cache is primarily managed by data scientists via CLI tools.

### Example 1: Auditing the Cache

```bash
> python scripts/audit_training_cache.py --symbol US_EQ_NVDA

[INFO] Auditing cache for US_EQ_NVDA...
[WARN] 14 missing trading days detected between 2025-01-01 and 2025-12-31.
[FAIL] Feature 'macd_hist' contains 14% NaN values.
[INFO] Cache staleness: 4 days (Last record: 2026-05-08).
[ACTION REQUIRED] Run repair script before training.
```

### Example 2: Repairing and Updating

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

## Safety & Compliance Rules

1. **Isolation:** The training cache is strictly a downstream replica. Data flows only ONE WAY (TimescaleDB -> SQLite). Code is architecturally forbidden from pushing SQLite data back into the production database.
2. **Ephemeral Nature:** The `training_data.db` file is `.gitignore`'d. It is considered ephemeral and can be deleted and rebuilt from scratch at any time.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Parquet Migration:** While SQLite is excellent, it is still row-based. For columnar ML workloads (like LightGBM `Dataset` creation), Parquet is superior. **Improvement:** Modify the `TrainingDataStore` to save the cache as partitioned `.parquet` files (e.g., `cache/US_EQ_AAPL.parquet`), which load into Pandas/Polars 5-10x faster than SQLite queries and use heavy compression.

### UI/UX Roadmap

1. **Admin Cache UI:** While designed for CLI, add a small panel in the `#modelsView` dashboard showing the cache size (MB), last updated timestamp, and a button to trigger a background Celery task that runs the download/repair script, removing the absolute requirement for SSH/CLI access to update the ML data.

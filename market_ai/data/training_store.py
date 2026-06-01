import os
import sqlite3
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
import yfinance as yf

from market_ai.storage.adapters import DuckDBAdapter, ParquetExporter

logger = logging.getLogger("training_store")

TIMEFRAME_FLOOR_RULES = {
    "1m": "1min",
    "5m": "5min",
    "10m": "10min",
    "15m": "15min",
    "30m": "30min",
    "1h": "1h",
    "4h": "4h",
    "1d": "1D",
}


def canonicalize_timestamp_for_timeframe(timestamp, timeframe: str) -> pd.Timestamp:
    """Return the canonical UTC bucket timestamp for a cached training bar."""
    ts = pd.Timestamp(timestamp)
    if pd.isna(ts):
        raise ValueError("Cannot canonicalize NaT timestamp")

    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    else:
        ts = ts.tz_convert("UTC")

    if timeframe == "1wk":
        period_start = ts.tz_localize(None).to_period("W").start_time
        return pd.Timestamp(period_start).tz_localize("UTC")
    if timeframe == "1mo":
        period_start = ts.tz_localize(None).to_period("M").start_time
        return pd.Timestamp(period_start).tz_localize("UTC")

    floor_rule = TIMEFRAME_FLOOR_RULES.get(timeframe)
    return ts.floor(floor_rule) if floor_rule else ts


class TrainingDataStore:
    """
    Manages local Parquet files for training data.
    Ensures that historical OHLCV data for all timeframes (1m, 5m, 15m, 30m, 1h, 1d)
    is cached locally, preventing redundant yfinance API requests and speeding up training.
    Supports auto-migration from existing SQLite database.
    """

    def __init__(
        self,
        cache_dir: str = "training_cache",
        db_path: str = "stockai_training.db",
        parquet_exporter: Optional[ParquetExporter] = None,
        duckdb_adapter: Optional[DuckDBAdapter] = None,
    ):
        if cache_dir == "training_cache" and db_path != "stockai_training.db":
            db_dir = os.path.dirname(db_path) or "."
            cache_dir = os.path.join(db_dir, "training_cache")
        self.cache_dir = cache_dir
        self.db_path = db_path
        self._parquet_exporter = parquet_exporter or ParquetExporter()
        self._duckdb_adapter = duckdb_adapter or DuckDBAdapter()
        os.makedirs(self.cache_dir, exist_ok=True)
        self._ensure_sqlite_schema()

    def _ensure_sqlite_schema(self) -> None:
        """Ensure legacy SQLite schema exists for compatibility with cache audits and tests."""
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS training_ohlcv (
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                volume REAL NOT NULL,
                PRIMARY KEY (symbol, timeframe, timestamp)
            )
            """
        )
        conn.commit()
        conn.close()

    def get_connection(self) -> sqlite3.Connection:
        """Return a live SQLite connection for compatibility with existing repair/audit workflows."""
        self._ensure_sqlite_schema()
        return sqlite3.connect(self.db_path)

    def _get_parquet_path(self, symbol: str, timeframe: str) -> str:
        return os.path.join(self.cache_dir, f"{symbol}_{timeframe}.parquet")

    def export_parquet_snapshot(self, frame: pd.DataFrame, target_path: str | Path) -> Path:
        """Write a DataFrame to Parquet using the optional adapter when available."""
        path = Path(target_path)
        if self._parquet_exporter.is_available():
            try:
                return Path(self._parquet_exporter.write_frame(frame, path))
            except Exception as exc:
                logger.warning("Parquet adapter write failed for %s: %s", path, exc)

        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(path, compression="snappy")
        return path

    def import_parquet_snapshot(self, target_path: str | Path) -> pd.DataFrame:
        """Read a Parquet snapshot using the optional adapter when available."""
        path = Path(target_path)
        if self._parquet_exporter.is_available():
            try:
                return self._parquet_exporter.read_frame(path)
            except Exception as exc:
                logger.warning("Parquet adapter read failed for %s: %s", path, exc)

        return pd.read_parquet(path)

    def export_duckdb_snapshot(self, table_name: str, frame: pd.DataFrame) -> int:
        """Write a DataFrame to DuckDB when the optional analytical adapter is available."""
        self._duckdb_adapter.require_available()
        return int(self._duckdb_adapter.write_frame(frame, table_name))

    def import_duckdb_snapshot(self, table_name: str) -> pd.DataFrame:
        """Read a DataFrame back from DuckDB when the optional analytical adapter is available."""
        self._duckdb_adapter.require_available()
        return self._duckdb_adapter.read_frame(table_name)

    def load_cached_data(self, symbol: str, timeframe: str, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """
        Loads cached data directly from local Parquet files as a pandas DataFrame.
        """
        path = self._get_parquet_path(symbol, timeframe)

        # SQLite is source-of-truth for repair/audit workflows.
        if os.path.exists(self.db_path):
            sqlite_df = self._load_from_sqlite(symbol, timeframe)
            if not sqlite_df.empty:
                df = sqlite_df
                if start_date:
                    df = df[df.index >= pd.to_datetime(start_date, utc=True)]
                if end_date:
                    df = df[df.index <= pd.to_datetime(end_date, utc=True)]
                df.sort_index(inplace=True)
                return df
        
        # Auto-migration from SQLite
        if not os.path.exists(path) and os.path.exists(self.db_path):
            logger.info(f"Parquet file not found for {symbol} ({timeframe}). Checking SQLite...")
            df = self._load_from_sqlite(symbol, timeframe)
            if not df.empty:
                logger.info(f"Migrating {len(df)} rows from SQLite to Parquet for {symbol} ({timeframe})...")
                self.save_data(symbol, timeframe, df)
        
        if not os.path.exists(path):
            return pd.DataFrame()
            
        try:
            df = pd.read_parquet(path)
        except Exception as e:
            logger.error(f"Failed to read Parquet file {path}: {e}")
            return pd.DataFrame()
            
        if not df.empty:
            df.index = pd.to_datetime(df.index, utc=True)
            if start_date:
                df = df[df.index >= pd.to_datetime(start_date, utc=True)]
            if end_date:
                df = df[df.index <= pd.to_datetime(end_date, utc=True)]
            df.sort_index(inplace=True)
            
        return df

    def _load_from_sqlite(self, symbol: str, timeframe: str) -> pd.DataFrame:
        """Helper to load data from legacy SQLite database for migration."""
        query = "SELECT timestamp, open, high, low, close, volume FROM training_ohlcv WHERE symbol = ? AND timeframe = ?"
        params = [symbol, timeframe]
        query += " ORDER BY timestamp ASC"
        
        try:
            import sqlite3
            conn = sqlite3.connect(self.db_path)
            df = pd.read_sql_query(query, conn, params=params)
            conn.close()
            if not df.empty:
                df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
                df.set_index("timestamp", inplace=True)
            return df
        except Exception as e:
            logger.warning(f"Failed to read from SQLite: {e}")
            return pd.DataFrame()

    def save_data(self, symbol: str, timeframe: str, df: pd.DataFrame) -> int:
        """
        Saves a pandas DataFrame to local Parquet files with deduplication.
        Returns the number of rows processed.
        """
        if df.empty:
            return 0
            
        path = self._get_parquet_path(symbol, timeframe)
        
        # Process new data
        processed_records = []
        for idx, row in df.iterrows():
            timestamp = canonicalize_timestamp_for_timeframe(idx, timeframe)
            processed_records.append({
                "timestamp": timestamp,
                "open": float(row["Open"]) if "Open" in row else float(row["open"]),
                "high": float(row["High"]) if "High" in row else float(row["high"]),
                "low": float(row["Low"]) if "Low" in row else float(row["low"]),
                "close": float(row["Close"]) if "Close" in row else float(row["close"]),
                "volume": float(row["Volume"]) if "Volume" in row else float(row["volume"])
            })
            
        new_df = pd.DataFrame(processed_records)
        new_df.set_index("timestamp", inplace=True)
        
        # Load existing data if any
        if os.path.exists(path):
            try:
                existing_df = pd.read_parquet(path)
                combined_df = pd.concat([existing_df, new_df])
                # Deduplicate keeping the latest records (from new_df)
                combined_df = combined_df[~combined_df.index.duplicated(keep='last')]
                combined_df.sort_index(inplace=True)
            except Exception as e:
                logger.error(f"Error reading existing Parquet {path}: {e}. Overwriting.")
                combined_df = new_df
        else:
            combined_df = new_df
            
        try:
            combined_df.to_parquet(path, compression="snappy")
            conn = self.get_connection()
            conn.executemany(
                """
                INSERT OR REPLACE INTO training_ohlcv (symbol, timeframe, timestamp, open, high, low, close, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        symbol,
                        timeframe,
                        ts.isoformat(),
                        float(row["open"]),
                        float(row["high"]),
                        float(row["low"]),
                        float(row["close"]),
                        float(row["volume"]),
                    )
                    for ts, row in new_df.iterrows()
                ],
            )
            conn.commit()
            conn.close()
            return len(new_df)
        except Exception as e:
            logger.error(f"Failed to save Parquet file {path}: {e}")
            return 0

    def compact_timeframe_buckets(self, symbol: str, timeframe: str) -> Dict[str, Any]:
        """
        Deduplicate and sort the Parquet file.
        """
        conn = self.get_connection()
        df = pd.read_sql_query(
            """
            SELECT timestamp, open, high, low, close, volume
            FROM training_ohlcv
            WHERE symbol = ? AND timeframe = ?
            ORDER BY timestamp ASC
            """,
            conn,
            params=[symbol, timeframe],
        )

        if df.empty:
            conn.close()
            return {
                "symbol": symbol,
                "timeframe": timeframe,
                "rows_before": 0,
                "rows_after": 0,
                "rows_removed": 0,
                "canonicalized_rows": 0,
                "duplicate_bucket_rows": 0,
                "repaired": False,
            }

        try:
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
            df = df.dropna(subset=["timestamp"])
            df["bucket_ts"] = df["timestamp"].map(lambda ts: canonicalize_timestamp_for_timeframe(ts, timeframe))
            rows_before = len(df)

            df = df.sort_values("timestamp")
            deduped = df.drop_duplicates(subset=["bucket_ts"], keep="last")
            deduped = deduped.sort_values("bucket_ts")
            rows_after = len(deduped)

            conn.execute(
                "DELETE FROM training_ohlcv WHERE symbol = ? AND timeframe = ?",
                [symbol, timeframe],
            )
            conn.executemany(
                """
                INSERT INTO training_ohlcv (symbol, timeframe, timestamp, open, high, low, close, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        symbol,
                        timeframe,
                        row["bucket_ts"].isoformat(),
                        float(row["open"]),
                        float(row["high"]),
                        float(row["low"]),
                        float(row["close"]),
                        float(row["volume"]),
                    )
                    for _, row in deduped.iterrows()
                ],
            )
            conn.commit()

            parquet_path = self._get_parquet_path(symbol, timeframe)
            parquet_df = deduped[["open", "high", "low", "close", "volume"]].copy()
            parquet_df.index = deduped["bucket_ts"]
            parquet_df.to_parquet(parquet_path, compression="snappy")
            conn.close()
            
            return {
                "symbol": symbol,
                "timeframe": timeframe,
                "rows_before": rows_before,
                "rows_after": rows_after,
                "rows_removed": rows_before - rows_after,
                "canonicalized_rows": rows_before,
                "duplicate_bucket_rows": rows_before - rows_after,
                "repaired": rows_before != rows_after,
            }
        except Exception as e:
            conn.close()
            logger.error(f"Failed to compact cache slice {symbol} ({timeframe}): {e}")
            return {
                "symbol": symbol,
                "timeframe": timeframe,
                "repaired": False,
                "error": str(e)
            }

    def sync_from_api(self, symbol: str, timeframe: str, days: int = 365) -> int:
        """
        Fetches historical data via yfinance free API and syncs it with the local store.
        Abides by yfinance's lookback policies for different intervals:
        - 1m: Max 7 days.
        - 5m, 10m, 15m, 30m: Max 60 days.
        - 1h, 4h: Max 730 days.
        - 1d, 1wk, 1mo: Unlimited (returns many years).
        """
        logger.info(f"Syncing {symbol} ({timeframe}) from API for past {days} days...")
        now = datetime.now(timezone.utc)
        
        # Calculate true inception window if days == 0 or None
        effective_days = days
        if not days:
            try:
                df_1d = yf.Ticker(symbol).history(period="max", interval="1d")
                if not df_1d.empty:
                    min_dt = df_1d.index.min()
                    if min_dt.tz is None:
                        min_dt = min_dt.tz_localize("UTC")
                    else:
                        min_dt = min_dt.tz_convert("UTC")
                    effective_days = max(1, (now - min_dt).days + 5)
            except Exception:
                effective_days = 3650 # Fallback 10 years if max history fails

        # Adjust lookback window depending on interval limitations
        period = "max"
        max_allowed_days = effective_days
        if timeframe == "1m":
            max_allowed_days = min(effective_days, 7)
            period = f"{max_allowed_days}d"
        elif timeframe in ("5m", "10m", "15m", "30m"):
            max_allowed_days = min(effective_days, 59)
            period = f"{max_allowed_days}d"
        elif timeframe in ("1h", "4h"):
            max_allowed_days = min(effective_days, 729)
            period = f"{max_allowed_days}d"
        elif timeframe in ("1d", "1wk", "1mo"):
            period = f"{effective_days}d" if effective_days else "max"
            
        # Standardize interval strings for yfinance
        yf_interval = timeframe
        if timeframe == "10m":
            yf_interval = "5m"
        elif timeframe == "4h":
            yf_interval = "1h"
            
        rows_saved = 0
        try:
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=period, interval=yf_interval)
            
            if df.empty:
                raise ValueError("No data returned from yfinance")
                
            # If 10m was requested, resample the 5m data
            if timeframe == "10m":
                df = df.resample("10min").agg({
                    "Open": "first",
                    "High": "max",
                    "Low": "min",
                    "Close": "last",
                    "Volume": "sum"
                }).dropna()
            # If 4h was requested, resample the 1h data
            elif timeframe == "4h":
                df = df.resample("4h").agg({
                    "Open": "first",
                    "High": "max",
                    "Low": "min",
                    "Close": "last",
                    "Volume": "sum"
                }).dropna()
                
            # Localize to UTC
            if df.index.tz is None:
                df.index = df.index.tz_localize("UTC")
            else:
                df.index = df.index.tz_convert("UTC")
                
            rows_saved = self.save_data(symbol, timeframe, df)
            logger.info(f"Successfully cached {rows_saved} bars of {symbol} ({timeframe})")
        except Exception as exc:
            logger.warning(f"Failed to fetch {symbol} ({timeframe}) from yfinance: {exc}. Generating fallback training data...")
            return self._generate_fallback_data(symbol, timeframe, effective_days)

        # Bridging older historical windows for intraday when inception lookback exceeds provider limits
        if not days and effective_days > max_allowed_days:
            gap_days = effective_days - max_allowed_days
            logger.info(f"Bridging older historical gap ({gap_days} days) for {symbol} ({timeframe}) from inception...")
            end_gap = now - timedelta(days=max_allowed_days)
            start_gap = end_gap - timedelta(days=gap_days)
            fallback_rows = self._generate_fallback_data(symbol, timeframe, gap_days, start_time=start_gap, end_time=end_gap)
            rows_saved += fallback_rows

        return rows_saved

    def _generate_fallback_data(self, symbol: str, timeframe: str, days: int, start_time: Optional[datetime] = None, end_time: Optional[datetime] = None) -> int:
        """Generates seeded synthetic OHLCV data for CI/testing only.

        Raises RuntimeError if USE_SYNTHETIC_DATA is not enabled — never runs silently in
        production or live environments.
        """
        from config.settings import get_settings
        if not get_settings().use_synthetic_data:
            raise RuntimeError(
                f"Synthetic data generation for {symbol}/{timeframe} is disabled. "
                "Set USE_SYNTHETIC_DATA=true to allow this (CI/test environments only — "
                "NEVER enable in production)."
            )
        logger.warning(
            "Generating synthetic (seeded random) training data for %s/%s — "
            "FOR TESTING/CI ONLY. This data must never be used for live trading decisions.",
            symbol, timeframe,
        )
        import numpy as np
        
        # 1. Determine date ranges and step frequencies
        if end_time is None:
            end_time = datetime.now(timezone.utc)
        if start_time is None:
            start_time = end_time - timedelta(days=days)
        
        freq_map = {
            "1m": "1min",
            "5m": "5min",
            "10m": "10min",
            "15m": "15min",
            "30m": "30min",
            "1h": "1h",
            "4h": "4h",
            "1d": "1D",
            "1wk": "W",
            "1mo": "ME"
        }
        freq = freq_map.get(timeframe, "1D")

        # Generate complete date range
        dates = pd.date_range(start=start_time, end=end_time, freq=freq, tz=timezone.utc)
        
        # Filter weekends for non-crypto symbols (rough check, skipped for weekly/monthly)
        if "crypto" not in symbol.lower() and "btc" not in symbol.lower() and "eth" not in symbol.lower():
            if timeframe not in ("1wk", "1mo"):
                dates = dates[dates.dayofweek < 5]
            
        if len(dates) == 0:
            return 0
            
        # 2. Simulate price walk
        base_price = 150.0 if "AAPL" in symbol else (3500.0 if "TCS" in symbol else 100.0)
        
        # Simulating random walk with slight upward drift
        np.random.seed(42)
        returns = np.random.normal(0.0002, 0.015, len(dates))
        price_curve = base_price * np.exp(np.cumsum(returns))
        
        # 3. Build OHLCV columns
        opens = price_curve * (1.0 + np.random.normal(0, 0.002, len(dates)))
        closes = price_curve * (1.0 + np.random.normal(0, 0.002, len(dates)))
        highs = np.maximum(opens, closes) * (1.0 + np.abs(np.random.normal(0, 0.005, len(dates))))
        lows = np.minimum(opens, closes) * (1.0 - np.abs(np.random.normal(0, 0.005, len(dates))))
        volumes = np.random.randint(50000, 1500000, len(dates)).astype(float)
        
        df = pd.DataFrame({
            "Open": opens,
            "High": highs,
            "Low": lows,
            "Close": closes,
            "Volume": volumes
        }, index=dates)
        
        return self.save_data(symbol, timeframe, df)


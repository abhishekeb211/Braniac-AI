"""Offline training-cache quality audits.

The training cache is useful only when it is sufficiently fresh, dense, and
mathematically sane. This module inspects cached OHLCV bars before model
training jobs consume them.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Optional

import pandas as pd

from market_ai.data.training_store import TrainingDataStore, canonicalize_timestamp_for_timeframe


TIMEFRAME_DELTAS: dict[str, pd.Timedelta] = {
    "1m": pd.Timedelta(minutes=1),
    "5m": pd.Timedelta(minutes=5),
    "15m": pd.Timedelta(minutes=15),
    "30m": pd.Timedelta(minutes=30),
    "1h": pd.Timedelta(hours=1),
    "4h": pd.Timedelta(hours=4),
    "1d": pd.Timedelta(days=1),
    "1wk": pd.Timedelta(days=7),
    "1mo": pd.Timedelta(days=31),
}

GAP_TOLERANCES: dict[str, pd.Timedelta] = {
    "1m": pd.Timedelta(minutes=3),
    "5m": pd.Timedelta(minutes=15),
    "15m": pd.Timedelta(minutes=45),
    "30m": pd.Timedelta(minutes=90),
    "1h": pd.Timedelta(hours=8),
    "4h": pd.Timedelta(hours=24),
    "1d": pd.Timedelta(days=4),
    "1wk": pd.Timedelta(days=10),
    "1mo": pd.Timedelta(days=45),
}

BLOCKING_STATUSES = {"failed", "incomplete", "stale"}


@dataclass
class TrainingCacheReport:
    """Serializable audit result for one symbol/timeframe cache slice."""

    symbol: str
    timeframe: str
    status: str
    rows: int
    start: Optional[str] = None
    end: Optional[str] = None
    coverage_days: float = 0.0
    expected_rows: int = 0
    coverage_ratio: float = 0.0
    gap_count: int = 0
    max_gap_minutes: float = 0.0
    gap_ratio: float = 0.0
    stale_days: Optional[float] = None
    missing_ohlcv_rows: int = 0
    invalid_ohlc_rows: int = 0
    non_positive_volume_rows: int = 0
    duplicate_timestamp_rows: int = 0
    duplicate_timeframe_bucket_rows: int = 0
    ready_for_training: bool = False
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


class TrainingCacheAuditor:
    """Audits cached training OHLCV rows for readiness and data defects."""

    REQUIRED_COLUMNS = ("open", "high", "low", "close", "volume")

    def __init__(
        self,
        store: TrainingDataStore,
        *,
        min_rows: int = 50,
        max_gap_ratio: float = 0.05,
        max_stale_days: Optional[float] = None,
    ) -> None:
        self.store = store
        self.min_rows = min_rows
        self.max_gap_ratio = max_gap_ratio
        self.max_stale_days = max_stale_days

    def audit(
        self,
        symbol: str,
        timeframe: str,
        *,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        min_rows: Optional[int] = None,
        max_gap_ratio: Optional[float] = None,
        max_stale_days: Optional[float] = None,
        now: Optional[datetime] = None,
    ) -> TrainingCacheReport:
        df = self.store.load_cached_data(symbol, timeframe, start_date, end_date)
        return self.audit_frame(
            symbol,
            timeframe,
            df,
            min_rows=self.min_rows if min_rows is None else min_rows,
            max_gap_ratio=self.max_gap_ratio if max_gap_ratio is None else max_gap_ratio,
            max_stale_days=self.max_stale_days if max_stale_days is None else max_stale_days,
            now=now,
        )

    def audit_many(
        self,
        symbols: Iterable[str],
        timeframes: Iterable[str],
        *,
        min_rows: Optional[int] = None,
        max_gap_ratio: Optional[float] = None,
        max_stale_days: Optional[float] = None,
        now: Optional[datetime] = None,
    ) -> list[TrainingCacheReport]:
        reports: list[TrainingCacheReport] = []
        for symbol in symbols:
            for timeframe in timeframes:
                reports.append(
                    self.audit(
                        symbol,
                        timeframe,
                        min_rows=min_rows,
                        max_gap_ratio=max_gap_ratio,
                        max_stale_days=max_stale_days,
                        now=now,
                    )
                )
        return reports

    def audit_parquet_snapshot(
        self,
        symbol: str,
        timeframe: str,
        snapshot_path: str,
        *,
        min_rows: Optional[int] = None,
        max_gap_ratio: Optional[float] = None,
        max_stale_days: Optional[float] = None,
        now: Optional[datetime] = None,
    ) -> TrainingCacheReport:
        """Audit a Parquet snapshot through the optional storage adapter seam."""
        df = self.store.import_parquet_snapshot(snapshot_path)
        return self.audit_frame(
            symbol,
            timeframe,
            df,
            min_rows=self.min_rows if min_rows is None else min_rows,
            max_gap_ratio=self.max_gap_ratio if max_gap_ratio is None else max_gap_ratio,
            max_stale_days=self.max_stale_days if max_stale_days is None else max_stale_days,
            now=now,
        )

    def audit_duckdb_snapshot(
        self,
        symbol: str,
        timeframe: str,
        table_name: str,
        *,
        min_rows: Optional[int] = None,
        max_gap_ratio: Optional[float] = None,
        max_stale_days: Optional[float] = None,
        now: Optional[datetime] = None,
    ) -> TrainingCacheReport:
        """Audit a DuckDB snapshot through the optional storage adapter seam."""
        df = self.store.import_duckdb_snapshot(table_name)
        return self.audit_frame(
            symbol,
            timeframe,
            df,
            min_rows=self.min_rows if min_rows is None else min_rows,
            max_gap_ratio=self.max_gap_ratio if max_gap_ratio is None else max_gap_ratio,
            max_stale_days=self.max_stale_days if max_stale_days is None else max_stale_days,
            now=now,
        )

    def audit_frame(
        self,
        symbol: str,
        timeframe: str,
        df: pd.DataFrame,
        *,
        min_rows: int,
        max_gap_ratio: float,
        max_stale_days: Optional[float],
        now: Optional[datetime] = None,
    ) -> TrainingCacheReport:
        reasons: list[str] = []
        rows = len(df)

        if rows == 0:
            return TrainingCacheReport(
                symbol=symbol,
                timeframe=timeframe,
                status="failed",
                rows=0,
                reasons=["no_cached_rows"],
            )

        working = self._normalize_frame(df)
        start_ts = working.index.min()
        end_ts = working.index.max()
        start = start_ts.isoformat()
        end = end_ts.isoformat()

        coverage_days = max(0.0, (end_ts - start_ts).total_seconds() / 86400.0)
        expected_rows = self._expected_rows(timeframe, start_ts, end_ts)
        coverage_ratio = round(rows / expected_rows, 4) if expected_rows else 0.0

        duplicate_timestamp_rows = int(working.index.duplicated().sum())
        missing_ohlcv_rows = int(working[list(self.REQUIRED_COLUMNS)].isna().any(axis=1).sum())
        invalid_ohlc_rows = self._count_invalid_ohlc_rows(working)
        non_positive_volume_rows = int((working["volume"] <= 0).fillna(False).sum())
        duplicate_timeframe_bucket_rows = self._count_duplicate_timeframe_bucket_rows(timeframe, working)
        gap_count, max_gap_minutes, gap_ratio = self._gap_metrics(timeframe, working)
        stale_days = self._stale_days(end_ts, now)

        if rows < min_rows:
            reasons.append(f"row_count_below_minimum:{rows}<{min_rows}")
        if duplicate_timestamp_rows:
            reasons.append(f"duplicate_timestamp_rows:{duplicate_timestamp_rows}")
        if duplicate_timeframe_bucket_rows:
            reasons.append(f"duplicate_timeframe_bucket_rows:{duplicate_timeframe_bucket_rows}")
        if missing_ohlcv_rows:
            reasons.append(f"missing_ohlcv_rows:{missing_ohlcv_rows}")
        if invalid_ohlc_rows:
            reasons.append(f"invalid_ohlc_rows:{invalid_ohlc_rows}")
        if non_positive_volume_rows:
            reasons.append(f"non_positive_volume_rows:{non_positive_volume_rows}")
        if gap_ratio > max_gap_ratio:
            reasons.append(f"gap_ratio_above_threshold:{gap_ratio:.4f}>{max_gap_ratio:.4f}")
        if max_stale_days is not None and stale_days is not None and stale_days > max_stale_days:
            reasons.append(f"stale_cache_days:{stale_days:.2f}>{max_stale_days:.2f}")

        status = self._status_for(
            rows=rows,
            min_rows=min_rows,
            invalid_ohlc_rows=invalid_ohlc_rows,
            missing_ohlcv_rows=missing_ohlcv_rows,
            duplicate_timestamp_rows=duplicate_timestamp_rows,
            duplicate_timeframe_bucket_rows=duplicate_timeframe_bucket_rows,
            max_stale_days=max_stale_days,
            stale_days=stale_days,
            gap_ratio=gap_ratio,
            max_gap_ratio=max_gap_ratio,
            non_positive_volume_rows=non_positive_volume_rows,
        )

        return TrainingCacheReport(
            symbol=symbol,
            timeframe=timeframe,
            status=status,
            rows=rows,
            start=start,
            end=end,
            coverage_days=round(coverage_days, 4),
            expected_rows=expected_rows,
            coverage_ratio=coverage_ratio,
            gap_count=gap_count,
            max_gap_minutes=round(max_gap_minutes, 4),
            gap_ratio=round(gap_ratio, 4),
            stale_days=round(stale_days, 4) if stale_days is not None else None,
            missing_ohlcv_rows=missing_ohlcv_rows,
            invalid_ohlc_rows=invalid_ohlc_rows,
            non_positive_volume_rows=non_positive_volume_rows,
            duplicate_timestamp_rows=duplicate_timestamp_rows,
            duplicate_timeframe_bucket_rows=duplicate_timeframe_bucket_rows,
            ready_for_training=status not in BLOCKING_STATUSES,
            reasons=reasons,
        )

    def _normalize_frame(self, df: pd.DataFrame) -> pd.DataFrame:
        working = df.copy()
        working.index = pd.to_datetime(working.index, utc=True, errors="coerce")
        working = working[~working.index.isna()].sort_index()

        for col in self.REQUIRED_COLUMNS:
            if col not in working:
                working[col] = pd.NA
            working[col] = pd.to_numeric(working[col], errors="coerce")

        return working

    def _expected_rows(
        self,
        timeframe: str,
        start_ts: pd.Timestamp,
        end_ts: pd.Timestamp,
    ) -> int:
        delta = TIMEFRAME_DELTAS.get(timeframe)
        if delta is None or end_ts <= start_ts:
            return len(pd.DatetimeIndex([start_ts]))
        span = end_ts - start_ts
        return int(span / delta) + 1

    def _count_invalid_ohlc_rows(self, df: pd.DataFrame) -> int:
        ohlc = df[["open", "high", "low", "close"]]
        positive_prices = (ohlc > 0).all(axis=1)
        high_ge_bounds = df["high"] >= df[["open", "close"]].max(axis=1)
        low_le_bounds = df["low"] <= df[["open", "close"]].min(axis=1)
        high_ge_low = df["high"] >= df["low"]
        valid = positive_prices & high_ge_bounds & low_le_bounds & high_ge_low
        return int((~valid.fillna(False)).sum())

    def _count_duplicate_timeframe_bucket_rows(self, timeframe: str, df: pd.DataFrame) -> int:
        if len(df) < 2:
            return 0

        buckets = [canonicalize_timestamp_for_timeframe(ts, timeframe) for ts in df.index]

        return int(pd.Index(buckets).duplicated().sum())

    def _gap_metrics(self, timeframe: str, df: pd.DataFrame) -> tuple[int, float, float]:
        if len(df) < 2:
            return 0, 0.0, 0.0

        tolerance = GAP_TOLERANCES.get(timeframe, TIMEFRAME_DELTAS.get(timeframe, pd.Timedelta(days=1)) * 3)
        deltas = df.index.to_series().diff().dropna()
        gap_count = int((deltas > tolerance).sum())
        max_gap_minutes = float(deltas.max().total_seconds() / 60.0) if not deltas.empty else 0.0
        gap_ratio = gap_count / max(1, len(df) - 1)
        return gap_count, max_gap_minutes, gap_ratio

    def _stale_days(self, end_ts: pd.Timestamp, now: Optional[datetime]) -> Optional[float]:
        reference = now or datetime.now(timezone.utc)
        if reference.tzinfo is None:
            reference = reference.replace(tzinfo=timezone.utc)
        reference_ts = pd.Timestamp(reference).tz_convert("UTC")
        return max(0.0, (reference_ts - end_ts).total_seconds() / 86400.0)

    def _status_for(
        self,
        *,
        rows: int,
        min_rows: int,
        invalid_ohlc_rows: int,
        missing_ohlcv_rows: int,
        duplicate_timestamp_rows: int,
        duplicate_timeframe_bucket_rows: int,
        max_stale_days: Optional[float],
        stale_days: Optional[float],
        gap_ratio: float,
        max_gap_ratio: float,
        non_positive_volume_rows: int,
    ) -> str:
        if rows < min_rows:
            return "incomplete"
        if (
            invalid_ohlc_rows
            or missing_ohlcv_rows
            or duplicate_timestamp_rows
            or duplicate_timeframe_bucket_rows
        ):
            return "failed"
        if max_stale_days is not None and stale_days is not None and stale_days > max_stale_days:
            return "stale"
        if gap_ratio > max_gap_ratio or non_positive_volume_rows:
            return "warning"
        return "clean"


def summarize_reports(reports: Iterable[TrainingCacheReport]) -> dict:
    items = list(reports)
    by_status: dict[str, int] = {}
    for report in items:
        by_status[report.status] = by_status.get(report.status, 0) + 1

    return {
        "total_reports": len(items),
        "ready_for_training": sum(1 for report in items if report.ready_for_training),
        "blocked": sum(1 for report in items if report.status in BLOCKING_STATUSES),
        "total_rows": sum(report.rows for report in items),
        "by_status": by_status,
    }

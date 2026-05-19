"""
OHLCV data quality validator.

Checks run after every ingestion. Results are written to `data_quality_checks`.

Quality statuses:
  clean          — all checks pass, no issues
  warning        — minor issues (e.g. a few zero-volume bars) but usable
  incomplete     — missing candles or duplicates detected
  failed         — structural issues (high < low, OHLC range violations)
  stale          — last bar is older than expected close time
  adjustment_pending — unapplied corporate action exists for this symbol
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any

import pandas as pd

from market_ai.data.assets.exchange_calendar import market_close_utc

logger = logging.getLogger(__name__)


QualityStatus = str  # clean | warning | incomplete | failed | stale | adjustment_pending


@dataclass
class QualityIssue:
    check: str
    severity: str  # warning | error
    detail: str
    count: int = 0


@dataclass
class QualityResult:
    status: QualityStatus
    issues: list[QualityIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "issues": [
                {"check": i.check, "severity": i.severity, "detail": i.detail, "count": i.count}
                for i in self.issues
            ],
        }


def check_missing_candles(df: pd.DataFrame, exchange: str) -> QualityIssue | None:
    """Detect unexpected gaps in the daily bar sequence (weekdays only)."""
    if df.empty or len(df) < 2:
        return None
    dates = pd.DatetimeIndex(df.index).normalize()
    # Build expected weekdays between first and last date
    full_range = pd.bdate_range(start=dates.min(), end=dates.max())
    actual_set = set(dates.date)
    expected_set = set(full_range.date)
    missing = expected_set - actual_set
    if missing:
        return QualityIssue(
            check="missing_candles",
            severity="error",
            detail=f"{len(missing)} expected trading day(s) missing",
            count=len(missing),
        )
    return None


def check_duplicate_candles(df: pd.DataFrame) -> QualityIssue | None:
    """Detect duplicate timestamps."""
    dupes = df.index.duplicated().sum()
    if dupes > 0:
        return QualityIssue(
            check="duplicate_candles",
            severity="error",
            detail=f"{dupes} duplicate timestamp(s) found",
            count=int(dupes),
        )
    return None


def check_invalid_ohlc(df: pd.DataFrame) -> QualityIssue | None:
    """Detect bars where high < low or open/close outside high/low range."""
    if df.empty:
        return None
    h, l, o, c = df["high"], df["low"], df["open"], df["close"]
    bad_hl = (h < l).sum()
    bad_open = ((o > h) | (o < l)).sum()
    bad_close = ((c > h) | (c < l)).sum()
    total = int(bad_hl + bad_open + bad_close)
    if total > 0:
        return QualityIssue(
            check="invalid_ohlc",
            severity="error",
            detail=f"{bad_hl} high<low, {bad_open} open OOB, {bad_close} close OOB",
            count=total,
        )
    return None


def check_zero_volume(df: pd.DataFrame, threshold: float = 0.05) -> QualityIssue | None:
    """Flag if more than `threshold` fraction of bars have zero volume."""
    if df.empty or "volume" not in df.columns:
        return None
    zero_count = (df["volume"].fillna(0) == 0).sum()
    fraction = zero_count / len(df)
    if fraction > threshold:
        return QualityIssue(
            check="zero_volume",
            severity="warning",
            detail=f"{zero_count} zero-volume bars ({fraction:.1%})",
            count=int(zero_count),
        )
    return None


def check_outlier_candles(df: pd.DataFrame, z_threshold: float = 5.0) -> QualityIssue | None:
    """Detect bars with returns exceeding z_threshold standard deviations."""
    if df.empty or len(df) < 10 or "close" not in df.columns:
        return None
    returns = df["close"].pct_change().dropna()
    if returns.std() == 0:
        return None
    z_scores = (returns - returns.mean()).abs() / returns.std()
    outliers = (z_scores > z_threshold).sum()
    if outliers > 0:
        return QualityIssue(
            check="outlier_candles",
            severity="warning",
            detail=f"{outliers} return outlier(s) exceeding {z_threshold}σ",
            count=int(outliers),
        )
    return None


def check_stale_data(df: pd.DataFrame, exchange: str) -> QualityIssue | None:
    """Check if the most recent bar is older than expected for the exchange."""
    if df.empty:
        return QualityIssue(check="stale_data", severity="error", detail="No bars found", count=0)
    latest = pd.Timestamp(df.index[-1]).to_pydatetime()
    if latest.tzinfo is None:
        latest = latest.replace(tzinfo=timezone.utc)
    # Map exchange alias to calendar type
    cal = "nse" if exchange.upper() in ("NSE", "BSE") else "nyse" if exchange.upper() == "NYSE" else "crypto"
    expected_close = market_close_utc(cal, date.today())  # type: ignore[arg-type]
    now = datetime.now(timezone.utc)
    # If market closed more than 26 hours ago and latest bar is older than yesterday, it's stale
    if now > expected_close + timedelta(hours=26) and latest < expected_close - timedelta(hours=26):
        return QualityIssue(
            check="stale_data",
            severity="error",
            detail=f"Latest bar {latest.date()} is stale; expected up to {expected_close.date()}",
            count=1,
        )
    return None


def compute_quality_status(issues: list[QualityIssue]) -> QualityStatus:
    """Derive overall status from the list of issues."""
    if not issues:
        return "clean"
    has_error = any(i.severity == "error" for i in issues)
    checks = {i.check for i in issues}
    if "invalid_ohlc" in checks or "duplicate_candles" in checks:
        return "failed"
    if "stale_data" in checks:
        return "stale"
    if "missing_candles" in checks:
        return "incomplete"
    if has_error:
        return "failed"
    return "warning"  # only warnings remain


def validate_ohlcv(
    df: pd.DataFrame,
    exchange: str = "NSE",
    has_unapplied_ca: bool = False,
    interval: str = "1d",
) -> QualityResult:
    """
    Run all OHLCV quality checks and return a QualityResult.

    Args:
        df: DataFrame with DatetimeIndex and columns [open, high, low, close, volume].
        exchange: Exchange name (NSE, BSE, NYSE, CRYPTO).
        has_unapplied_ca: If True, status will be overridden to adjustment_pending.
    """
    logger.info(
        "[START] validate_ohlcv | exchange=%s, has_unapplied_ca=%s, empty=%s",
        exchange, has_unapplied_ca, df.empty if hasattr(df, "empty") else "N/A"
    )
    issues: list[QualityIssue] = []

    try:
        if not isinstance(df, pd.DataFrame):
            logger.error("[CRITICAL FAILURE] Input to validate_ohlcv is not a pandas DataFrame")
            return QualityResult(
                status="failed",
                issues=[QualityIssue(check="dataframe_type", severity="error", detail="Input is not a pandas DataFrame", count=1)]
            )
        if df.empty:
            return QualityResult(
                status="failed",
                issues=[QualityIssue(check="empty_ohlcv", severity="error", detail="No bars found", count=0)],
            )

        for check_name, check_fn in (
            ("duplicate_candles", lambda: check_duplicate_candles(df)),
            ("invalid_ohlc", lambda: check_invalid_ohlc(df)),
            ("zero_volume", lambda: check_zero_volume(df)),
            ("outlier_candles", lambda: check_outlier_candles(df)),
        ):
            try:
                issue = check_fn()
                if issue is not None:
                    issues.append(issue)
            except Exception as exc:
                logger.warning(
                    "[MITIGATED EXCEPTION] Quality check '%s' failed to execute: %s",
                    check_name, str(exc), exc_info=True
                )
                issues.append(
                    QualityIssue(
                        check=check_name,
                        severity="error",
                        detail=f"Check failed during execution: {str(exc)}",
                        count=1,
                    )
                )

        if interval == "1d":
            for check_name, check_fn in (
                ("missing_candles", lambda: check_missing_candles(df, exchange)),
                ("stale_data", lambda: check_stale_data(df, exchange)),
            ):
                try:
                    issue = check_fn()
                    if issue is not None:
                        issues.append(issue)
                except Exception as exc:
                    logger.warning(
                        "[MITIGATED EXCEPTION] Quality check '%s' failed to execute: %s",
                        check_name,
                        str(exc),
                        exc_info=True,
                    )
                    issues.append(
                        QualityIssue(
                            check=check_name,
                            severity="error",
                            detail=f"Check failed during execution: {str(exc)}",
                            count=1,
                        )
                    )

        status = compute_quality_status(issues)
        if has_unapplied_ca:
            status = "adjustment_pending"
            issues.append(
                QualityIssue(
                    check="corporate_action_pending",
                    severity="warning",
                    detail="Unapplied corporate action exists — prices may be unadjusted",
                    count=1,
                )
            )

        logger.info("[SUCCESS] validate_ohlcv completed. Status: %s, Issues Count: %d", status, len(issues))
        return QualityResult(status=status, issues=issues)

    except Exception as exc:
        logger.error(
            "[CRITICAL FAILURE] validate_ohlcv crashed unexpectedly! Details: %s",
            str(exc), exc_info=True
        )
        return QualityResult(
            status="failed",
            issues=[QualityIssue(check="global_validator", severity="error", detail=f"Validator crashed: {str(exc)}", count=1)]
        )

import logging
import numpy as np
import pandas as pd
from typing import Optional

logger = logging.getLogger("validation")

def validate_ohlcv_quality(ohlcv: pd.DataFrame, symbol: Optional[str] = None) -> dict:
    """
    Validates pricing variables in dataframes and flags structural outliers.
    
    Parameters:
        ohlcv: pd.DataFrame with columns: open, high, low, close, volume
        symbol: optional asset descriptor for logging
        
    Returns:
        dict: {
            "status": "CLEAN" | "WARNING" | "INVALID",
            "warnings": list of warning and error messages,
            "error_count": int,
            "warning_count": int
        }
    """
    sym = symbol or "UNKNOWN"
    warnings = []
    errors = []

    if ohlcv.empty:
        return {
            "status": "INVALID",
            "warnings": ["DataFrame is empty"],
            "error_count": 1,
            "warning_count": 0
        }

    # Verify duplicate timestamps
    if ohlcv.index.duplicated().any():
        errors.append("Duplicate index timestamps detected")

    # Verify column presence
    required_cols = ["open", "high", "low", "close", "volume"]
    missing_cols = [col for col in required_cols if col not in ohlcv.columns]
    if missing_cols:
        errors.append(f"Missing required columns: {missing_cols}")
        return {
            "status": "INVALID",
            "warnings": errors,
            "error_count": len(errors),
            "warning_count": 0
        }

    # Check completeness (any NaNs)
    if ohlcv[required_cols].isna().any().any():
        nan_rows = ohlcv[ohlcv[required_cols].isna().any(axis=1)]
        warnings.append(f"Incomplete sessions: {len(nan_rows)} rows contain NaN values.")

    # Convert to numeric to perform comparisons safely
    df = ohlcv.copy()
    for col in required_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Verify pricing bounds
    # Check if high < low
    bad_hl = df[df["high"] < df["low"]]
    if not bad_hl.empty:
        errors.append(f"Invalid pricing bounds: High < Low on {len(bad_hl)} rows.")

    # Check if open/close lies outside high/low range
    bad_open_high = df[df["open"] > df["high"]]
    bad_close_high = df[df["close"] > df["high"]]
    bad_open_low = df[df["open"] < df["low"]]
    bad_close_low = df[df["close"] < df["low"]]

    pricing_rel_issues = len(bad_open_high) + len(bad_close_high) + len(bad_open_low) + len(bad_close_low)
    if pricing_rel_issues > 0:
        errors.append(f"Invalid pricing bounds: Open or Close outside High-Low range on {pricing_rel_issues} instances.")

    # Flag high volume anomalies (> 10x of rolling median volume)
    if len(df) >= 5:
        rolling_median_vol = df["volume"].rolling(5, min_periods=1).median()
        vol_ratio = df["volume"] / (rolling_median_vol + 1e-9)
        high_vol_spikes = df[vol_ratio > 10.0]
        if not high_vol_spikes.empty:
            max_ratio = vol_ratio.max()
            warnings.append(f"Abnormal Volume Spike (Ratio: {max_ratio:.1f}x)")

    # Flag abnormal price spikes (> 50% change in close vs previous close)
    if len(df) >= 2:
        price_change = df["close"].pct_change().abs()
        price_spikes = df[price_change > 0.50]
        if not price_spikes.empty:
            max_change = price_change.max() * 100
            warnings.append(f"Abnormal Price Spike ({max_change:.1f}% change)")

    # Determine overall status
    if errors:
        status = "INVALID"
        msg = f"Data quality validation failed for symbol {sym}. Errors: {', '.join(errors)}"
        logger.error(msg)
    elif warnings:
        status = "WARNING"
        msg = f"Validation warnings logged for symbol {sym}. Issues: {', '.join(warnings)}"
        logger.warning(msg)
    else:
        status = "CLEAN"
        msg = f"Data quality validation complete for symbol {sym}. Status: CLEAN"
        logger.info(msg)

    return {
        "status": status,
        "warnings": errors + warnings,
        "error_count": len(errors),
        "warning_count": len(warnings)
    }

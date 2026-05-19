import logging
import numpy as np
import pandas as pd
from typing import Optional

logger = logging.getLogger("moving_averages")

def compute_moving_averages(prices: pd.Series, period: int, exponential: bool = False, symbol: Optional[str] = None) -> pd.Series:
    """
    Calculates moving average trendlines over historical closing price series.
    
    Parameters:
        prices: pd.Series of closing prices
        period: lookback window length
        exponential: toggle for EMA computation
        symbol: optional asset descriptor for warning/success logging
        
    Returns:
        pd.Series - Calculated moving average output values.
    """
    sym = symbol or "UNKNOWN"
    n_rows = len(prices)
    
    if n_rows < period:
        msg = f"Insufficient history for symbol {sym}. Row count: {n_rows}. Period {period} {'EMA' if exponential else 'SMA'} skipped."
        logger.warning(msg)
        return pd.Series(np.nan, index=prices.index, name=f"{'ema' if exponential else 'sma'}_{period}")
        
    if exponential:
        result = prices.ewm(span=period, adjust=False).mean()
        result.name = f"ema_{period}"
    else:
        result = prices.rolling(window=period).mean()
        result.name = f"sma_{period}"
        
    logger.info(f"Moving averages computed for symbol {sym}. period: {period}. Status: SUCCESS")
    return result

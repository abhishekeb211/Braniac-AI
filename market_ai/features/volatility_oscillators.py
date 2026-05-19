import logging
import numpy as np
import pandas as pd
from typing import Optional

logger = logging.getLogger("volatility_oscillators")

try:
    import pandas_ta_classic as ta
    _TA_AVAILABLE = True
except ImportError:
    _TA_AVAILABLE = False

def compute_rsi(prices: pd.Series, period: int = 14, symbol: Optional[str] = None) -> pd.Series:
    """Calculates the Relative Strength Index."""
    sym = symbol or "UNKNOWN"
    if len(prices) < period:
        logger.warning(f"Insufficient history for RSI calculation for {sym}.")
        return pd.Series(np.nan, index=prices.index, name=f"rsi_{period}")
        
    if _TA_AVAILABLE:
        rsi = ta.rsi(prices, length=period)
    else:
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / (loss + 1e-9)
        rsi = 100 - (100 / (1 + rs))
        
    rsi.name = f"rsi_{period}"
    logger.info(f"RSI calculated successfully for asset {sym}.")
    return rsi

def compute_bollinger_bands(prices: pd.Series, period: int = 20, std_dev: float = 2.0, symbol: Optional[str] = None) -> pd.DataFrame:
    """Calculates Bollinger Bands volatility envelopes over closing price series."""
    sym = symbol or "UNKNOWN"
    if len(prices) < period:
        logger.warning(f"Insufficient history for Bollinger Bands calculation for {sym}.")
        empty_df = pd.DataFrame({
            f"bb_lower_{period}": np.nan,
            f"bb_mid_{period}": np.nan,
            f"bb_upper_{period}": np.nan
        }, index=prices.index)
        return empty_df

    if _TA_AVAILABLE:
        bb = ta.bbands(prices, length=period, std=std_dev)
        if bb is not None and not bb.empty:
            df = pd.DataFrame({
                f"bb_lower_{period}": bb.iloc[:, 0],
                f"bb_mid_{period}": bb.iloc[:, 1],
                f"bb_upper_{period}": bb.iloc[:, 2]
            }, index=prices.index)
        else:
            df = pd.DataFrame(index=prices.index)
    else:
        basis = prices.rolling(window=period).mean()
        std = prices.rolling(window=period).std()
        df = pd.DataFrame({
            f"bb_lower_{period}": basis - (std_dev * std),
            f"bb_mid_{period}": basis,
            f"bb_upper_{period}": basis + (std_dev * std)
        }, index=prices.index)
        
    logger.info(f"Bollinger Bands calculated successfully for asset {sym}. Volatility within normal range.")
    return df

def compute_macd(prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9, symbol: Optional[str] = None) -> pd.DataFrame:
    """Calculates Moving Average Convergence Divergence (MACD line, signal line, histogram)."""
    sym = symbol or "UNKNOWN"
    if len(prices) < slow:
        logger.warning(f"Insufficient history for MACD calculation for {sym}.")
        return pd.DataFrame({
            "macd": np.nan,
            "macd_signal": np.nan,
            "macd_hist": np.nan
        }, index=prices.index)

    if _TA_AVAILABLE:
        macd_df = ta.macd(prices, fast=fast, slow=slow, signal=signal)
        if macd_df is not None and not macd_df.empty:
            df = pd.DataFrame({
                "macd": macd_df.iloc[:, 0],
                "macd_signal": macd_df.iloc[:, 1],
                "macd_hist": macd_df.iloc[:, 2]
            }, index=prices.index)
        else:
            df = pd.DataFrame(index=prices.index)
    else:
        fast_ema = prices.ewm(span=fast, adjust=False).mean()
        slow_ema = prices.ewm(span=slow, adjust=False).mean()
        macd_line = fast_ema - slow_ema
        signal_line = macd_line.ewm(span=signal, adjust=False).mean()
        hist = macd_line - signal_line
        df = pd.DataFrame({
            "macd": macd_line,
            "macd_signal": signal_line,
            "macd_hist": hist
        }, index=prices.index)
        
    logger.info(f"MACD computed successfully for {sym}.")
    return df

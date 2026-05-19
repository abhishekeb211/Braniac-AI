"""
BSE Bhavcopy client — downloads end-of-day bhavcopy CSV from BSE India
and parses it for EOD price validation against yfinance data.

Bhavcopy is a daily file published by BSE after market close.
URL format: https://www.bseindia.com/download/BhavCopy/Equity/EQ_ISINCODE_{DDMMYY}_F.ZIP

This client is used for validation only — if yfinance and bhavcopy
close prices diverge by more than MISMATCH_THRESHOLD, the audit row
is flagged as 'mismatch' for human review.
"""

from __future__ import annotations

import io
import logging
import zipfile
from datetime import date
from typing import Optional

import pandas as pd
import requests

from market_ai.data.sources.rate_limit_manager import get_rate_manager

logger = logging.getLogger(__name__)

MISMATCH_THRESHOLD = 0.02   # 2% divergence triggers a mismatch flag
_rate = get_rate_manager()

# BSE bhavcopy base URL (equity segment)
_BHAVCOPY_URL = (
    "https://www.bseindia.com/download/BhavCopy/Equity/EQ_ISINCODE_{date_str}_F.ZIP"
)


class BseBhavCopyClient:
    """Downloads and parses BSE Equity bhavcopy for a given trade date."""

    SOURCE_NAME = "bse_bhavcopy"

    def fetch(self, trade_date: date) -> pd.DataFrame:
        """
        Download and parse the BSE bhavcopy CSV for `trade_date`.

        Returns
        -------
        pd.DataFrame
            Columns: sc_code (BSE code), sc_name, open, high, low, close, volume
            Returns empty DataFrame if download fails.
        """
        _rate.wait_if_needed(self.SOURCE_NAME)
        date_str = trade_date.strftime("%d%m%y")
        url = _BHAVCOPY_URL.format(date_str=date_str)
        logger.info("Downloading BSE bhavcopy: %s", url)

        try:
            resp = requests.get(url, timeout=30, headers={"User-Agent": "StockAI/1.0"})
            resp.raise_for_status()
        except requests.RequestException as exc:
            logger.warning("BSE bhavcopy download failed for %s: %s", trade_date, exc)
            return pd.DataFrame()

        try:
            with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                csv_name = next((n for n in zf.namelist() if n.endswith(".CSV")), None)
                if csv_name is None:
                    logger.warning("No CSV found in bhavcopy ZIP for %s", trade_date)
                    return pd.DataFrame()
                with zf.open(csv_name) as f:
                    df = pd.read_csv(f)
        except Exception as exc:
            logger.warning("BSE bhavcopy parse error for %s: %s", trade_date, exc)
            return pd.DataFrame()

        # Normalise column names
        df.columns = [c.strip().lower() for c in df.columns]
        rename = {
            "sc_code": "sc_code",
            "sc_name": "sc_name",
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
            "no_trdng": "volume",
            "isin_code": "isin",
        }
        df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
        return df

    def validate_close(
        self,
        bse_df: pd.DataFrame,
        isin: str,
        yfinance_close: float,
    ) -> dict:
        """
        Compare the BSE bhavcopy close price against the yfinance close price.

        Returns
        -------
        dict with keys: status ("validated" | "mismatch" | "not_found"),
                        bse_close (float | None), divergence (float | None)
        """
        if bse_df.empty or "isin" not in bse_df.columns:
            return {"status": "not_found", "bse_close": None, "divergence": None}

        row = bse_df[bse_df["isin"].str.strip() == isin.strip()]
        if row.empty:
            return {"status": "not_found", "bse_close": None, "divergence": None}

        bse_close = float(row.iloc[0]["close"])
        divergence = abs(bse_close - yfinance_close) / (yfinance_close or 1)

        if divergence > MISMATCH_THRESHOLD:
            logger.warning(
                "BSE/yfinance mismatch for ISIN %s: bse=%.4f yf=%.4f divergence=%.2f%%",
                isin, bse_close, yfinance_close, divergence * 100,
            )
            return {"status": "mismatch", "bse_close": bse_close, "divergence": divergence}

        return {"status": "validated", "bse_close": bse_close, "divergence": divergence}

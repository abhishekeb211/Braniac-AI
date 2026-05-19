"""
NSE unofficial reports client stub.

Uses publicly available NSE CSV/Excel reports for enrichment only.
This is NOT a production-grade source. Use only as last-resort enrichment.

Priority in India equity pipeline:
  1. BSE bhavcopy (validation)
  2. yfinance .NS/.BO (primary OHLCV)
  3. Angel One SmartAPI (optional)
  4. Zerodha Kite Connect (optional, paid)
  5. THIS CLIENT (last resort)
"""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd
import requests

from market_ai.data.sources.rate_limit_manager import get_rate_manager

logger = logging.getLogger(__name__)
_rate = get_rate_manager()

# NSE FO bhavcopy as a reference endpoint (unofficial, may break)
_NSE_FO_BHAVCOPY_URL = (
    "https://www.nseindia.com/content/historical/EQUITIES/{year}/{month}/cm{date_str}bhav.csv.zip"
)


class NseReportsClient:
    """Unofficial NSE reports client — enrichment only."""

    SOURCE_NAME = "nse_unofficial"

    def fetch_cm_bhavcopy(self, trade_date: date) -> pd.DataFrame:
        """
        Attempt to download NSE Capital Market bhavcopy.
        Returns empty DataFrame if unavailable.

        Note: NSE blocks automated downloads without browser-like headers/sessions.
        This is provided as a best-effort stub; use BSE bhavcopy as the primary validator.
        """
        _rate.wait_if_needed(self.SOURCE_NAME)

        _MONTH_MAP = {
            1: "JAN", 2: "FEB", 3: "MAR", 4: "APR",
            5: "MAY", 6: "JUN", 7: "JUL", 8: "AUG",
            9: "SEP", 10: "OCT", 11: "NOV", 12: "DEC",
        }
        date_str = trade_date.strftime("%d%b%Y").upper()
        url = _NSE_FO_BHAVCOPY_URL.format(
            year=trade_date.year,
            month=_MONTH_MAP[trade_date.month],
            date_str=date_str,
        )

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Referer": "https://www.nseindia.com/",
            "Accept-Language": "en-US,en;q=0.9",
        }

        try:
            resp = requests.get(url, headers=headers, timeout=20)
            resp.raise_for_status()
            import io, zipfile
            with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                csv_name = zf.namelist()[0]
                with zf.open(csv_name) as f:
                    df = pd.read_csv(f)
            df.columns = [c.strip().lower() for c in df.columns]
            return df
        except Exception as exc:
            logger.warning("NSE bhavcopy fetch failed for %s: %s", trade_date, exc)
            return pd.DataFrame()

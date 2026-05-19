"""
Celery task: validate Indian equity EOD prices against BSE bhavcopy.

Runs daily ~1 hour after India ingestion via Celery Beat.
Writes 'validated' or 'mismatch' audit rows for each asset with an ISIN.
"""

from __future__ import annotations

import logging
from datetime import date

from services.worker.celery_app import app
from market_ai.data.assets.symbol_registry import INDIA_EQUITIES
from market_ai.data.sources.bse_bhavcopy_client import BseBhavCopyClient
from market_ai.data.assets.exchange_calendar import last_trading_day
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import Asset, OhlcvBar, DataSourceAudit
from sqlalchemy import select

logger = logging.getLogger(__name__)
_bse = BseBhavCopyClient()


@app.task(
    name="services.worker.tasks.validate_india_eod.validate_india_eod",
    bind=True,
    max_retries=2,
)
def validate_india_eod(self):
    import asyncio
    asyncio.run(_validate_batch())


async def _validate_batch():
    trade_date = last_trading_day("nse")
    logger.info("Validating India EOD for trade_date=%s", trade_date)

    # Download bhavcopy once for the whole batch
    bse_df = _bse.fetch(trade_date)
    if bse_df.empty:
        logger.warning("BSE bhavcopy unavailable for %s — skipping validation", trade_date)
        return

    async with AsyncSessionLocal() as db:
        for asset_record in INDIA_EQUITIES:
            isin = asset_record.get("isin")
            if not isin:
                continue

            internal = asset_record["internal_symbol"]
            try:
                result = await db.execute(
                    select(Asset).where(Asset.internal_symbol == internal)
                )
                asset = result.scalar_one_or_none()
                if not asset:
                    continue

                # Get the most recent yfinance close for this asset
                bar_result = await db.execute(
                    select(OhlcvBar)
                    .where(
                        OhlcvBar.asset_id == asset.id,
                        OhlcvBar.interval == "1d",
                    )
                    .order_by(OhlcvBar.time.desc())
                    .limit(1)
                )
                latest_bar = bar_result.scalar_one_or_none()
                if not latest_bar or latest_bar.close is None:
                    continue

                yf_close = float(latest_bar.close)
                validation = _bse.validate_close(bse_df, isin, yf_close)

                audit = DataSourceAudit(
                    asset_id=asset.id,
                    source="bse_bhavcopy",
                    provider_symbol=isin,
                    data_type="eod_validation",
                    start_time=trade_date,
                    end_time=trade_date,
                    rows_fetched=1,
                    rows_inserted=0,
                    status=validation["status"],
                    error_message=(
                        f"divergence={validation['divergence']:.4f} "
                        f"bse_close={validation['bse_close']}"
                        if validation["status"] == "mismatch"
                        else None
                    ),
                )
                db.add(audit)
                await db.commit()
                logger.info(
                    "India EOD validate %s [ISIN=%s]: %s",
                    internal, isin, validation["status"],
                )

            except Exception as exc:
                logger.exception("EOD validate failed for %s: %s", internal, exc)
                await db.rollback()


if __name__ == "__main__":
    import asyncio
    asyncio.run(_validate_batch())

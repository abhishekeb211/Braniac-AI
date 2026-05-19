"""
Celery task: ingest all Indian equity OHLCV bars.

Runs daily after NSE close via Celery Beat.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from services.worker.celery_app import app
from market_ai.data.assets.symbol_registry import INDIA_EQUITIES, INDIA_INDICES
from market_ai.data.assets.exchange_calendar import is_trading_day
from market_ai.data.sources import source_router
from market_ai.data.quality.ohlcv_validator import validate_ohlcv
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import Asset, OhlcvBar, DataSourceAudit, DataQualityCheck
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

logger = logging.getLogger(__name__)


@app.task(
    name="services.worker.tasks.ingest_indian_equities.ingest_all_india_equities",
    bind=True,
    max_retries=3,
)
def ingest_all_india_equities(self):
    import asyncio
    asyncio.run(_ingest_india_batch())


async def _ingest_india_batch():
    end = date.today()

    # Holiday guard: skip on NSE non-trading days
    if not is_trading_day(end, "nse"):
        logger.info("India ingest skipped — %s is not an NSE trading day", end)
        return

    start = end - timedelta(days=7)
    all_india = INDIA_EQUITIES + INDIA_INDICES

    async with AsyncSessionLocal() as db:
        for asset_record in all_india:
            internal = asset_record["internal_symbol"]
            try:
                result = await db.execute(
                    select(Asset).where(Asset.internal_symbol == internal)
                )
                asset = result.scalar_one_or_none()
                if not asset:
                    logger.warning("Asset %s not in DB — skipping", internal)
                    continue

                df, source = source_router.fetch_ohlcv(asset_record, start, end, "1d")

                rows_fetched = len(df)
                rows_inserted = 0
                rows_skipped = 0
                rows_failed = 0
                status = "success"
                ingestion_status = "success"
                error_msg = None

                if df.empty:
                    status = "error"
                    ingestion_status = "failed"
                    error_msg = "No data returned"
                else:
                    records = [
                        {
                            "asset_id": asset.id,
                            "time": idx.to_pydatetime(),
                            "interval": "1d",
                            "open": float(row["open"]) if row.get("open") is not None else None,
                            "high": float(row["high"]) if row.get("high") is not None else None,
                            "low": float(row["low"]) if row.get("low") is not None else None,
                            "close": float(row["close"]) if row.get("close") is not None else None,
                            "volume": float(row["volume"]) if row.get("volume") is not None else None,
                            "source": source,
                        }
                        for idx, row in df.iterrows()
                    ]
                    stmt = pg_insert(OhlcvBar.__table__).values(records)
                    stmt = stmt.on_conflict_do_nothing(index_elements=["asset_id", "time", "interval"])
                    res = await db.execute(stmt)
                    rows_inserted = res.rowcount if res.rowcount >= 0 else 0
                    rows_skipped = rows_fetched - rows_inserted
                    if rows_inserted == 0 and rows_fetched > 0:
                        ingestion_status = "partial"  # all rows were duplicate skips

                audit = DataSourceAudit(
                    asset_id=asset.id,
                    source=source,
                    provider_symbol=asset_record.get("yahoo_symbol", internal),
                    data_type="ohlcv",
                    start_time=start,
                    end_time=end,
                    rows_fetched=rows_fetched,
                    rows_inserted=rows_inserted,
                    rows_skipped=rows_skipped,
                    rows_failed=rows_failed,
                    ingestion_status=ingestion_status,
                    status=status,
                    error_message=error_msg,
                )
                db.add(audit)
                await db.commit()
                logger.info(
                    "India ingest %s: fetched=%d inserted=%d skipped=%d",
                    internal, rows_fetched, rows_inserted, rows_skipped,
                )

                # Data quality check
                if not df.empty:
                    qr = validate_ohlcv(df, exchange="NSE")
                    dqc = DataQualityCheck(
                        asset_id=asset.id,
                        check_date=datetime.utcnow(),
                        exchange="NSE",
                        status=qr.status,
                        issues=qr.to_dict()["issues"],
                    )
                    db.add(dqc)
                    await db.commit()

            except Exception as exc:
                logger.exception("India ingest failed for %s: %s", internal, exc)
                await db.rollback()


if __name__ == "__main__":
    import asyncio
    asyncio.run(_ingest_india_batch())

#!/usr/bin/env python3
"""
Backfill script — fetches historical OHLCV bars and writes them to the DB.

Useful for priming the database before Celery Beat's daily schedule kicks in.
Idempotent: bars already in the DB are skipped (ON CONFLICT DO NOTHING).

Usage:
    # Backfill 365 days of daily bars for all US equities
    python scripts/backfill_ohlcv.py --asset-type equity_us --days 365

    # Backfill specific symbols
    python scripts/backfill_ohlcv.py --symbols US_EQ_AAPL,US_EQ_MSFT --days 90

    # Crypto 4-hour bars for 30 days
    python scripts/backfill_ohlcv.py --asset-type crypto --days 30 --interval 4h

    # Inside Docker:
    docker compose exec api python scripts/backfill_ohlcv.py --asset-type equity_us --days 365
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from datetime import date, timedelta

# Ensure project root is on PYTHONPATH
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("backfill")


async def _backfill(
    asset_records: list[dict],
    start: date,
    end: date,
    interval: str,
    dry_run: bool,
) -> None:
    from sqlalchemy import select
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    from market_ai.data.sources import source_router
    from market_ai.db.models import Asset, DataSourceAudit, OhlcvBar
    from market_ai.db.session import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        for asset_record in asset_records:
            internal = asset_record["internal_symbol"]
            try:
                result = await db.execute(
                    select(Asset).where(Asset.internal_symbol == internal)
                )
                asset = result.scalar_one_or_none()
                if not asset:
                    logger.warning("Asset %s not found in DB — run seed_assets.py first", internal)
                    continue

                if dry_run:
                    logger.info(
                        "[DRY RUN] Would fetch %s | %s → %s | interval=%s",
                        internal, start, end, interval,
                    )
                    continue

                logger.info("Fetching %s  %s → %s  [%s]", internal, start, end, interval)
                df, source = source_router.fetch_ohlcv(asset_record, start, end, interval)

                rows_fetched = len(df)
                rows_inserted = 0
                status = "success"
                error_msg = None

                if df.empty:
                    status = "error"
                    error_msg = "No data returned by source"
                    logger.warning("  No data for %s", internal)
                else:
                    records = [
                        {
                            "asset_id": asset.id,
                            "time":     idx.to_pydatetime(),
                            "interval": interval,
                            "open":     float(row["open"])   if row.get("open")   is not None else None,
                            "high":     float(row["high"])   if row.get("high")   is not None else None,
                            "low":      float(row["low"])    if row.get("low")    is not None else None,
                            "close":    float(row["close"])  if row.get("close")  is not None else None,
                            "volume":   float(row["volume"]) if row.get("volume") is not None else None,
                            "source":   source,
                        }
                        for idx, row in df.iterrows()
                    ]
                    stmt = pg_insert(OhlcvBar.__table__).values(records)
                    stmt = stmt.on_conflict_do_nothing(
                        index_elements=["asset_id", "time", "interval"]
                    )
                    res = await db.execute(stmt)
                    rows_inserted = res.rowcount or rows_fetched
                    logger.info(
                        "  fetched=%d  inserted=%d  source=%s",
                        rows_fetched, rows_inserted, source,
                    )

                audit = DataSourceAudit(
                    asset_id=asset.id,
                    source=source,
                    provider_symbol=asset_record.get("yahoo_symbol", internal),
                    data_type="ohlcv",
                    start_time=start,
                    end_time=end,
                    rows_fetched=rows_fetched,
                    rows_inserted=rows_inserted,
                    status=status,
                    error_message=error_msg,
                )
                db.add(audit)
                await db.commit()

            except Exception as exc:
                logger.exception("Backfill failed for %s: %s", internal, exc)
                await db.rollback()


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill historical OHLCV bars into the DB.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--asset-type",
        choices=["equity_us", "equity_india", "crypto", "index"],
        help="Backfill all assets of this type",
    )
    group.add_argument(
        "--symbols",
        help="Comma-separated list of internal_symbol values to backfill",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=365,
        help="Number of calendar days to look back (default: 365)",
    )
    parser.add_argument(
        "--interval",
        default="1d",
        help="Bar interval: 1d, 1h, 4h, etc. (default: 1d)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be fetched without writing to the DB",
    )
    args = parser.parse_args()

    from market_ai.data.assets.symbol_registry import ALL_ASSETS

    if args.symbols:
        requested = set(s.strip() for s in args.symbols.split(","))
        asset_records = [a for a in ALL_ASSETS if a["internal_symbol"] in requested]
        missing = requested - {a["internal_symbol"] for a in asset_records}
        if missing:
            logger.warning("Unknown symbols (will be skipped): %s", ", ".join(sorted(missing)))
    elif args.asset_type:
        asset_records = [a for a in ALL_ASSETS if a["asset_type"] == args.asset_type]
    else:
        parser.error("Specify either --asset-type or --symbols")

    if not asset_records:
        logger.error("No matching assets found.")
        sys.exit(1)

    end   = date.today()
    start = end - timedelta(days=args.days)

    logger.info(
        "Backfilling %d assets | %s → %s | interval=%s%s",
        len(asset_records), start, end, args.interval,
        "  [DRY RUN]" if args.dry_run else "",
    )
    asyncio.run(_backfill(asset_records, start, end, args.interval, args.dry_run))
    logger.info("Done.")


if __name__ == "__main__":
    main()

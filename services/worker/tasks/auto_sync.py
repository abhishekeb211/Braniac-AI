"""
Celery task: Repair & Sync All active assets in registry.
Fetches daily EOD history, resamples locally to weekly (1w) and monthly (1M),
validates data quality, records audit logs, and invalidates details caches.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
import pandas as pd

from services.worker.celery_app import app
from config.settings import get_settings

logger = logging.getLogger(__name__)


@app.task(name="services.worker.tasks.auto_sync.auto_sync_all_assets_task", bind=True)
def auto_sync_all_assets_task(self, task_id: str, force_full_history: bool = True, include_intraday: bool = False):
    """Celery background worker task to run the global registry-wide auto-sync pipeline."""
    import asyncio
    asyncio.run(_run_auto_sync(task_id, force_full_history, include_intraday))


async def _run_auto_sync(task_id: str, force_full_history: bool, include_intraday: bool):
    import json
    from redis.asyncio import Redis
    from market_ai.db.session import AsyncSessionLocal
    from market_ai.db.models import Asset, OhlcvBar, DataSourceAudit, DataQualityCheck
    from market_ai.data.assets.asset_resolver import resolve_to_record
    from market_ai.data.sources import source_router
    from market_ai.data.sources.source_router import default_history_start
    from market_ai.data.quality.ohlcv_validator import validate_ohlcv
    from sqlalchemy import select
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    settings = get_settings()
    redis_client = Redis.from_url(settings.redis_url)
    state_key = f"task:auto-sync:{task_id}"

    # 1. Fetch all active assets from DB
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Asset).where(Asset.active == True))
        active_assets = result.scalars().all()

    total_assets = len(active_assets)
    state = {
        "status": "running",
        "percent": 0.0,
        "processed_assets": 0,
        "total_assets": total_assets,
        "rows_fetched": 0,
        "rows_inserted": 0,
        "failures": [],
        "current_symbol": ""
    }
    await redis_client.set(state_key, json.dumps(state))

    processed_count = 0
    failures = []

    for asset in active_assets:
        symbol = asset.internal_symbol
        state["current_symbol"] = symbol
        await redis_client.set(state_key, json.dumps(state))

        try:
            record = resolve_to_record(symbol)
            if force_full_history:
                start = default_history_start(record, "1d")
            else:
                start = date.today() - timedelta(days=30)
            end = date.today()

            # Fetch daily OHLCV bars via the unified source router
            fetch_result = source_router.fetch_ohlcv_with_metadata(record, start, end, "1d")
            df = fetch_result.dataframe
            source_used = fetch_result.source

            rows_fetched = len(df)
            state["rows_fetched"] += rows_fetched

            if df.empty:
                logger.warning("No daily bars returned for symbol %s", symbol)
                failures.append({"symbol": symbol, "error": "No daily bars returned from source router."})
                state["failures"] = failures
                processed_count += 1
                state["processed_assets"] = processed_count
                state["percent"] = round((processed_count / total_assets) * 100, 2)
                await redis_client.set(state_key, json.dumps(state))
                continue

            # Ensure DatetimeIndex for proper resampling
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index)
            df = df.sort_index()

            # Resample locally to weekly and monthly
            df_weekly = df.resample("W-FRI").agg({
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum"
            }).dropna(subset=["open", "high", "low", "close"])

            pandas_version = pd.__version__
            resample_rule = "ME" if int(pandas_version.split(".")[0]) >= 2 else "M"
            df_monthly = df.resample(resample_rule).agg({
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum"
            }).dropna(subset=["open", "high", "low", "close"])

            # Run data quality check on daily bars
            exchange = record.get("exchange") or ("CRYPTO" if record.get("asset_type") == "crypto" else "NYSE")
            quality = validate_ohlcv(df, exchange=exchange, has_unapplied_ca=False, interval="1d")
            quality_dict = quality.to_dict()

            # Prepare insertion lists
            records = []
            
            # Daily bars
            for idx, row in df.iterrows():
                records.append({
                    "asset_id": asset.id,
                    "time": idx.to_pydatetime(),
                    "interval": "1d",
                    "open": float(row["open"]) if pd.notna(row.get("open")) else None,
                    "high": float(row["high"]) if pd.notna(row.get("high")) else None,
                    "low": float(row["low"]) if pd.notna(row.get("low")) else None,
                    "close": float(row["close"]) if pd.notna(row.get("close")) else None,
                    "volume": float(row["volume"]) if pd.notna(row.get("volume")) else None,
                    "source": source_used,
                })

            # Weekly derived bars
            for idx, row in df_weekly.iterrows():
                records.append({
                    "asset_id": asset.id,
                    "time": idx.to_pydatetime(),
                    "interval": "1w",
                    "open": float(row["open"]) if pd.notna(row.get("open")) else None,
                    "high": float(row["high"]) if pd.notna(row.get("high")) else None,
                    "low": float(row["low"]) if pd.notna(row.get("low")) else None,
                    "close": float(row["close"]) if pd.notna(row.get("close")) else None,
                    "volume": float(row["volume"]) if pd.notna(row.get("volume")) else None,
                    "source": f"{source_used}_derived",
                })

            # Monthly derived bars
            for idx, row in df_monthly.iterrows():
                records.append({
                    "asset_id": asset.id,
                    "time": idx.to_pydatetime(),
                    "interval": "1M",
                    "open": float(row["open"]) if pd.notna(row.get("open")) else None,
                    "high": float(row["high"]) if pd.notna(row.get("high")) else None,
                    "low": float(row["low"]) if pd.notna(row.get("low")) else None,
                    "close": float(row["close"]) if pd.notna(row.get("close")) else None,
                    "volume": float(row["volume"]) if pd.notna(row.get("volume")) else None,
                    "source": f"{source_used}_derived",
                })

            rows_inserted = 0
            if records:
                async with AsyncSessionLocal() as db_session:
                    try:
                        stmt = pg_insert(OhlcvBar.__table__).values(records)
                        stmt = stmt.on_conflict_do_nothing(index_elements=["asset_id", "time", "interval"])
                        res = await db_session.execute(stmt)
                        rows_inserted = res.rowcount if res.rowcount is not None and res.rowcount >= 0 else len(records)

                        audit = DataSourceAudit(
                            asset_id=asset.id,
                            source=source_used,
                            provider_symbol=record.get("yahoo_symbol") or record.get("ccxt_symbol") or symbol,
                            data_type="ohlcv",
                            start_time=start,
                            end_time=end,
                            rows_fetched=rows_fetched,
                            rows_inserted=rows_inserted,
                            status="success",
                        )
                        db_session.add(audit)
                        db_session.add(
                            DataQualityCheck(
                                asset_id=asset.id,
                                check_date=datetime.now(timezone.utc),
                                exchange=exchange,
                                status=quality.status,
                                issues=quality_dict["issues"],
                            )
                        )
                        await db_session.commit()
                        total_inserted = rows_inserted
                        state["rows_inserted"] += total_inserted
                    except Exception as exc:
                        await db_session.rollback()
                        logger.exception("Database insert failed for auto-sync on asset %s", symbol)
                        failures.append({"symbol": symbol, "error": f"DB insert failed: {exc}"})
                        state["failures"] = failures

            # Wildcard cache invalidation
            try:
                pattern = f"cache:details:{symbol}:*"
                keys = await redis_client.keys(pattern)
                if keys:
                    await redis_client.delete(*keys)
                    logger.info("Invalidated %d cached keys for symbol %s", len(keys), symbol)
            except Exception as exc:
                logger.warning("Cache invalidation failed for symbol %s: %s", symbol, exc)

        except Exception as exc:
            logger.exception("Auto-sync error on symbol %s", symbol)
            failures.append({"symbol": symbol, "error": str(exc)})
            state["failures"] = failures

        processed_count += 1
        state["processed_assets"] = processed_count
        state["percent"] = round((processed_count / total_assets) * 100, 2)
        await redis_client.set(state_key, json.dumps(state))

    # Complete the global task execution status
    state["status"] = "success" if len(failures) < total_assets else "failed"
    state["current_symbol"] = ""
    await redis_client.set(state_key, json.dumps(state))
    await redis_client.close()

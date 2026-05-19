"""
Ingest router — trigger data ingestion for US equities, Indian equities, and crypto.

POST /api/v1/ingest/us/equities
POST /api/v1/ingest/india/equities
POST /api/v1/ingest/crypto
GET  /api/v1/ingest/ohlcv/{internal_symbol}
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import pandas as pd

from config.settings import get_settings
from market_ai.db.session import get_db
from market_ai.db.models import Asset, OhlcvBar, DataSourceAudit, DataQualityCheck, CorporateAction
from market_ai.data.assets.asset_resolver import resolve_to_record, AssetNotFoundError
from market_ai.data.sources import source_router
from market_ai.data.compliance import enforce_data_compliance
from market_ai.data.quality.ohlcv_validator import validate_ohlcv

logger = logging.getLogger(__name__)
router = APIRouter()
settings = get_settings()


class IngestRequest(BaseModel):
    symbol: str = Field(..., description="Any supported symbol: internal, display, yahoo, ccxt")
    start: Optional[date] = Field(None, description="Start date (default: 2 years ago)")
    end: Optional[date] = Field(None, description="End date (default: today)")
    interval: str = Field("1d", description="Bar interval: 1d, 1h, 5m")


class IngestResponse(BaseModel):
    internal_symbol: str
    interval: str
    start: date
    end: date
    source: str
    rows_fetched: int
    rows_inserted: int
    status: str
    message: str
    quality_status: str
    quality_issues: list[dict] = Field(default_factory=list)
    source_attempts: list[dict] = Field(default_factory=list)


class OnDemandIngestRequest(BaseModel):
    symbol: str = Field(..., description="Any supported symbol: internal, display, yahoo, ccxt")
    start: Optional[date] = Field(None, description="Optional override; default pulls provider history from earliest practical start")
    end: Optional[date] = Field(None, description="End date (default: today)")
    intervals: Optional[list[str]] = Field(None, description="Optional explicit intervals; default uses every supported interval")
    include_intraday: bool = Field(False, description="Include intraday intervals when DATA_LICENSE_MODE=licensed")


class OnDemandIngestResponse(BaseModel):
    internal_symbol: str
    display_symbol: str
    status: str
    total_rows_fetched: int
    total_rows_inserted: int
    intervals_requested: list[str]
    intervals_completed: list[IngestResponse] = Field(default_factory=list)
    intervals_skipped: list[dict] = Field(default_factory=list)


async def _run_ingest(symbol: str, start: date, end: date, interval: str, db: AsyncSession) -> IngestResponse:
    enforce_data_compliance(interval=interval, endpoint_type="api")
    try:
        record = resolve_to_record(symbol)
    except AssetNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

    internal_symbol = record["internal_symbol"]

    # Resolve asset DB row
    result = await db.execute(
        select(Asset).where(Asset.internal_symbol == internal_symbol)
    )
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(
            status_code=404,
            detail=f"Asset '{internal_symbol}' is registered in registry but not seeded in DB. Run seed script first.",
        )

    # Fetch from source router with an auditable fallback trail
    fetch_result = source_router.fetch_ohlcv_with_metadata(record, start, end, interval)
    df = fetch_result.dataframe
    source_used = fetch_result.source

    rows_fetched = len(df)
    rows_inserted = 0
    status = "success"
    message = ""

    pending_ca = (
        await db.execute(
            select(CorporateAction)
            .where(CorporateAction.asset_id == asset.id, CorporateAction.applied == False)
            .limit(1)
        )
    ).scalar_one_or_none()
    exchange = record.get("exchange") or ("CRYPTO" if record.get("asset_type") == "crypto" else "NYSE")
    quality = validate_ohlcv(df, exchange=exchange, has_unapplied_ca=pending_ca is not None, interval=interval)
    quality_dict = quality.to_dict()

    if df.empty:
        status = "error"
        message = f"All sources returned no data for {internal_symbol}."
    else:
        # Upsert rows into ohlcv_bars
        try:
            from sqlalchemy.dialects.postgresql import insert as pg_insert
            # Use raw Core insert for bulk efficiency
            records = [
                {
                    "asset_id": asset.id,
                    "time": idx.to_pydatetime(),
                    "interval": interval,
                    "open": _float_or_none(row["open"]),
                    "high": _float_or_none(row["high"]),
                    "low": _float_or_none(row["low"]),
                    "close": _float_or_none(row["close"]),
                    "volume": _float_or_none(row["volume"]),
                    "source": source_used,
                }
                for idx, row in df.iterrows()
            ]
            stmt = pg_insert(OhlcvBar.__table__).values(records)
            stmt = stmt.on_conflict_do_nothing(
                index_elements=["asset_id", "time", "interval"]
            )
            result = await db.execute(stmt)
            rows_inserted = result.rowcount if result.rowcount is not None and result.rowcount >= 0 else rows_fetched
            await db.commit()
            message = f"Inserted {rows_inserted} new bars."
        except Exception as exc:
            await db.rollback()
            logger.exception("DB insert failed for %s", internal_symbol)
            status = "error"
            message = f"DB insert error: {exc}"

    # Write audit row
    audit = DataSourceAudit(
        asset_id=asset.id,
        source=source_used,
        provider_symbol=record.get("yahoo_symbol") or record.get("ccxt_symbol") or internal_symbol,
        data_type="ohlcv",
        start_time=start,
        end_time=end,
        rows_fetched=rows_fetched,
        rows_inserted=rows_inserted,
        status=status,
        error_message=message if status == "error" else None,
    )
    db.add(audit)
    db.add(
        DataQualityCheck(
            asset_id=asset.id,
            check_date=datetime.combine(end, datetime.min.time(), tzinfo=timezone.utc),
            exchange=exchange,
            status=quality.status,
            issues=quality_dict["issues"],
        )
    )
    await db.commit()

    return IngestResponse(
        internal_symbol=internal_symbol,
        interval=interval,
        start=start,
        end=end,
        source=source_used,
        rows_fetched=rows_fetched,
        rows_inserted=rows_inserted,
        status=status,
        message=message,
        quality_status=quality.status,
        quality_issues=quality_dict["issues"],
        source_attempts=fetch_result.source_attempts,
    )


def _float_or_none(value) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)


def _default_range() -> tuple[date, date]:
    end = date.today()
    start = end - timedelta(days=730)  # 2 years
    return start, end


@router.post("/on-demand", response_model=OnDemandIngestResponse)
async def ingest_on_demand(payload: OnDemandIngestRequest, db: AsyncSession = Depends(get_db)):
    """
    Ingest every supported timeframe for a selected asset.

    By default this pulls the full practical history for EOD intervals from
    the provider's earliest available bar through today. Intraday intervals
    are included only when explicitly requested and DATA_LICENSE_MODE permits.
    """
    try:
        try:
            record = resolve_to_record(payload.symbol)
        except AssetNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e))

        end = payload.end or date.today()
        if end > date.today():
            raise HTTPException(status_code=400, detail="End date cannot be in the future.")

        include_intraday = payload.include_intraday and settings.data_license_mode == "licensed"
        intervals = payload.intervals or source_router.supported_intervals(record, include_intraday=include_intraday)
        intervals = list(dict.fromkeys(intervals))

        completed: list[IngestResponse] = []
        skipped: list[dict] = []

        for interval in intervals:
            start = payload.start or source_router.default_history_start(record, interval, end)
            try:
                completed.append(await _run_ingest(payload.symbol, start, end, interval, db))
            except HTTPException as exc:
                skipped.append(
                    {
                        "interval": interval,
                        "status": "skipped",
                        "reason": exc.detail,
                    }
                )
            except Exception as exc:
                logger.exception("Unexpected error in _run_ingest for %s", interval)
                skipped.append(
                    {
                        "interval": interval,
                        "status": "failed",
                        "reason": str(exc),
                    }
                )

        total_fetched = sum(item.rows_fetched for item in completed)
        total_inserted = sum(item.rows_inserted for item in completed)
        if completed and not skipped:
            status = "success"
        elif completed:
            status = "partial"
        else:
            status = "skipped"

        return OnDemandIngestResponse(
            internal_symbol=record["internal_symbol"],
            display_symbol=record.get("display_symbol", record["internal_symbol"]),
            status=status,
            total_rows_fetched=total_fetched,
            total_rows_inserted=total_inserted,
            intervals_requested=intervals,
            intervals_completed=completed,
            intervals_skipped=skipped,
        )
    except HTTPException as exc:
        raise exc
    except Exception as exc:
        logger.exception("Unhandled error in ingest_on_demand: %s", exc)
        raise HTTPException(status_code=500, detail=f"Unhandled error: {exc}")


@router.post("/us/equities", response_model=IngestResponse)
async def ingest_us_equity(payload: IngestRequest, db: AsyncSession = Depends(get_db)):
    start, end = payload.start or _default_range()[0], payload.end or _default_range()[1]
    return await _run_ingest(payload.symbol, start, end, payload.interval, db)


@router.post("/india/equities", response_model=IngestResponse)
async def ingest_india_equity(payload: IngestRequest, db: AsyncSession = Depends(get_db)):
    start, end = payload.start or _default_range()[0], payload.end or _default_range()[1]
    return await _run_ingest(payload.symbol, start, end, payload.interval, db)


@router.post("/crypto", response_model=IngestResponse)
async def ingest_crypto(payload: IngestRequest, db: AsyncSession = Depends(get_db)):
    start, end = payload.start or _default_range()[0], payload.end or _default_range()[1]
    return await _run_ingest(payload.symbol, start, end, payload.interval, db)


@router.get("/ohlcv/{internal_symbol}")
async def get_ohlcv(
    internal_symbol: str,
    interval: str = Query("1d"),
    limit: int = Query(100, ge=1, le=5000),
    db: AsyncSession = Depends(get_db),
):
    """Return the most recent OHLCV bars for an asset."""
    result = await db.execute(
        select(Asset).where(Asset.internal_symbol == internal_symbol)
    )
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{internal_symbol}' not found.")

    enforce_data_compliance(interval=interval, endpoint_type="api")
    bars_result = await db.execute(
        select(OhlcvBar)
        .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == interval)
        .order_by(OhlcvBar.time.desc())
        .limit(limit)
    )
    bars = bars_result.scalars().all()
    return [
        {
            "time": b.time,
            "open": float(b.open) if b.open else None,
            "high": float(b.high) if b.high else None,
            "low": float(b.low) if b.low else None,
            "close": float(b.close) if b.close else None,
            "volume": float(b.volume) if b.volume else None,
            "source": b.source,
        }
        for b in reversed(bars)
    ]


@router.post("/auto-sync-all")
async def trigger_auto_sync(db: AsyncSession = Depends(get_db)):
    """Trigger the global background ingestion repair and sync Celery task."""
    import uuid
    from services.worker.tasks.auto_sync import auto_sync_all_assets_task
    from market_ai.db.models import Asset

    result = await db.execute(select(Asset).where(Asset.active == True))
    active_assets = result.scalars().all()
    total_assets = len(active_assets)

    task_id = str(uuid.uuid4())
    auto_sync_all_assets_task.delay(task_id, force_full_history=True, include_intraday=False)

    return {
        "task_id": task_id,
        "status": "queued",
        "total_assets": total_assets
    }


@router.get("/auto-sync/status/{task_id}")
async def get_auto_sync_status(task_id: str):
    """Retrieve real-time telemetry progress of the auto-sync task from Redis."""
    import json
    from redis.asyncio import Redis
    from config.settings import get_settings

    settings = get_settings()
    redis_client = Redis.from_url(settings.redis_url)
    
    state_key = f"task:auto-sync:{task_id}"
    state_data = await redis_client.get(state_key)
    await redis_client.close()

    if not state_data:
        return {
            "status": "queued",
            "percent": 0.0,
            "processed_assets": 0,
            "total_assets": 0,
            "rows_fetched": 0,
            "rows_inserted": 0,
            "failures": [],
            "current_symbol": ""
        }

    return json.loads(state_data.decode("utf-8"))

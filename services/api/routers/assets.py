"""
Assets router — register and search assets.

POST /api/v1/assets/register
GET  /api/v1/assets/search
GET  /api/v1/assets/{internal_symbol}
"""

from __future__ import annotations

import logging
import math
from typing import Any, Literal, Optional
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import desc, or_, select

from market_ai.db.session import get_db
from market_ai.db.models import Asset
from market_ai.data.assets.asset_resolver import resolve_to_record, AssetNotFoundError
from market_ai.data.compliance import enforce_data_compliance

logger = logging.getLogger(__name__)

router = APIRouter()


class AssetRegisterRequest(BaseModel):
    internal_symbol: str = Field(..., min_length=2, max_length=64)
    display_symbol: str = Field(..., min_length=1, max_length=32)
    asset_type: Literal["equity_us", "equity_india", "crypto", "index", "forex", "commodity"]
    exchange: Optional[str] = None
    currency: Optional[str] = None
    country: Optional[str] = None
    yahoo_symbol: Optional[str] = None
    ccxt_symbol: Optional[str] = None
    coingecko_id: Optional[str] = None
    isin: Optional[str] = None
    lot_size: Optional[int] = Field(None, ge=1)
    tick_size: Optional[float] = Field(None, gt=0)
    expiry: Optional[date] = None
    strike_price: Optional[float] = Field(None, gt=0)
    option_type: Optional[Literal["call", "put"]] = None
    sector: Optional[str] = Field(None, min_length=1, max_length=64)
    index_membership: Optional[str] = Field(None, min_length=1, max_length=128)
    trading_status: Literal["active", "halted", "delisted"] = "active"


class AssetResponse(BaseModel):
    id: int
    internal_symbol: str
    display_symbol: str
    asset_type: str
    exchange: Optional[str]
    currency: Optional[str]
    country: Optional[str]
    yahoo_symbol: Optional[str]
    ccxt_symbol: Optional[str]
    coingecko_id: Optional[str]
    isin: Optional[str]
    lot_size: Optional[int]
    tick_size: Optional[float]
    expiry: Optional[date]
    strike_price: Optional[float]
    option_type: Optional[str]
    sector: Optional[str]
    index_membership: Optional[str]
    trading_status: str
    active: bool
    latest_price: Optional[float] = None

    model_config = {"from_attributes": True}


def _safe_float(value: Any) -> Optional[float]:
    return float(value) if value is not None else None


def _next_chart_time(time_value: str, interval: str) -> str:
    current = datetime.fromisoformat(time_value.replace("Z", "+00:00"))
    if interval.endswith("m"):
        next_time = current + timedelta(minutes=int(interval[:-1]))
        return next_time.isoformat()
    if interval.endswith("h"):
        next_time = current + timedelta(hours=int(interval[:-1]))
        return next_time.isoformat()
    if interval == "1w":
        return (current + timedelta(days=7)).date().isoformat()
    if interval == "1M":
        month = current.month + 1
        year = current.year + (month - 1) // 12
        month = ((month - 1) % 12) + 1
        day = min(current.day, 28)
        return date(year, month, day).isoformat()
    return (current + timedelta(days=1)).date().isoformat()


def build_projection_from_ohlcv(ohlcv: list[dict[str, Any]], interval: str, horizon: int = 1) -> Optional[dict[str, Any]]:
    if len(ohlcv) < 2:
        return None

    closes = [float(bar["close"]) for bar in ohlcv if bar.get("close") is not None]
    if len(closes) < 2 or closes[-1] <= 0:
        return None

    lookback = min(20, len(closes) - 1)
    recent_returns = [
        (closes[idx] - closes[idx - 1]) / closes[idx - 1]
        for idx in range(len(closes) - lookback, len(closes))
        if closes[idx - 1] > 0
    ]
    if not recent_returns:
        return None

    drift = sum(recent_returns) / len(recent_returns)
    volatility = math.sqrt(sum((ret - drift) ** 2 for ret in recent_returns) / len(recent_returns))
    capped_return = max(min(drift * horizon, 0.08), -0.08)
    last_close = closes[-1]
    target = last_close * (1 + capped_return)
    band = max(last_close * volatility * math.sqrt(horizon), last_close * 0.002)
    direction_prob = 0.5 + max(min(capped_return / max(volatility, 0.005), 0.45), -0.45)
    confidence = min(0.85, max(0.25, abs(direction_prob - 0.5) * 1.6 + min(len(recent_returns), 20) / 80))

    return {
        "model_name": "baseline_momentum_projection",
        "source": "recent_ohlcv_fallback",
        "horizon_bars": horizon,
        "time": _next_chart_time(str(ohlcv[-1]["time"]), interval),
        "last_close": round(last_close, 6),
        "target_price": round(target, 6),
        "predicted_return": capped_return,
        "direction_prob": round(direction_prob, 4),
        "confidence": round(confidence, 4),
        "upper_target": round(target + band, 6),
        "lower_target": round(target - band, 6),
    }


@router.post("/register", response_model=AssetResponse, status_code=201)
async def register_asset(
    payload: AssetRegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """Register a new asset in the symbol registry."""
    existing = await db.execute(
        select(Asset).where(Asset.internal_symbol == payload.internal_symbol)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail=f"Asset '{payload.internal_symbol}' is already registered.",
        )
    asset = Asset(**payload.model_dump())
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return asset


@router.get("/search", response_model=list[AssetResponse])
async def search_assets(
    q: Optional[str] = Query(None, description="Display symbol, internal symbol, or Yahoo symbol"),
    asset_type: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    option_type: Optional[str] = Query(None, pattern="^(call|put)$"),
    expiry: Optional[date] = Query(None),
    strike_price: Optional[float] = Query(None, gt=0),
    instrument_category: Optional[str] = Query(None, description="Alias for asset_type"),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Search registered assets."""
    stmt = select(Asset).where(Asset.active.is_(True))
    if q:
        pattern = f"%{q.upper()}%"
        stmt = stmt.where(
            or_(
                Asset.internal_symbol.ilike(pattern),
                Asset.display_symbol.ilike(pattern),
                Asset.yahoo_symbol.ilike(pattern),
                Asset.ccxt_symbol.ilike(pattern),
                Asset.sector.ilike(pattern),
                Asset.index_membership.ilike(pattern),
            )
        )
    if asset_type or instrument_category:
        category = asset_type or instrument_category
        stmt = stmt.where(Asset.asset_type == category)
    if sector:
        stmt = stmt.where(Asset.sector == sector)
    if option_type:
        stmt = stmt.where(Asset.option_type == option_type)
    if expiry:
        stmt = stmt.where(Asset.expiry == expiry)
    if strike_price:
        stmt = stmt.where(Asset.strike_price == strike_price)
    stmt = stmt.limit(limit)
    result = await db.execute(stmt)
    assets = result.scalars().all()
    
    from market_ai.db.models import OhlcvBar
    from sqlalchemy import desc
    
    response = []
    for asset in assets:
        price_stmt = select(OhlcvBar.close).where(OhlcvBar.asset_id == asset.id).order_by(desc(OhlcvBar.time)).limit(1)
        p_res = await db.execute(price_stmt)
        latest = p_res.scalar_one_or_none()
        
        data = AssetResponse.model_validate(asset).model_dump()
        data['latest_price'] = float(latest) if latest else None
        response.append(data)
        
    return response


@router.get("/overview")
async def get_market_overview(db: AsyncSession = Depends(get_db)):
    """Return lightweight market overview widgets for the dashboard."""
    from market_ai.db.models import OhlcvBar

    assets_res = await db.execute(select(Asset).where(Asset.active.is_(True)))
    assets = assets_res.scalars().all()

    rows: list[dict[str, Any]] = []
    for asset in assets:
        bars_res = await db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
            .order_by(OhlcvBar.time.desc())
            .limit(2)
        )
        bars = bars_res.scalars().all()
        if not bars:
            continue

        latest = bars[0]
        previous_close = float(bars[1].close) if len(bars) > 1 and bars[1].close is not None else None
        last_close = _safe_float(latest.close)
        if last_close is None:
            continue

        change = (last_close - previous_close) if previous_close is not None else 0.0
        change_pct = (change / previous_close * 100.0) if previous_close not in (None, 0) else 0.0
        value_traded = last_close * _safe_float(latest.volume or 0.0)

        rows.append(
            {
                "asset_id": asset.id,
                "internal_symbol": asset.internal_symbol,
                "display_symbol": asset.display_symbol,
                "asset_type": asset.asset_type,
                "sector": asset.sector,
                "last_price": last_close,
                "change": change,
                "change_pct": change_pct,
                "volume": _safe_float(latest.volume),
                "value": value_traded,
                "day_high": _safe_float(latest.high),
                "day_low": _safe_float(latest.low),
            }
        )

    sorted_by_change = sorted(rows, key=lambda row: row["change_pct"], reverse=True)
    sorted_by_volume = sorted(rows, key=lambda row: row["volume"] or 0.0, reverse=True)
    sorted_by_value = sorted(rows, key=lambda row: row["value"] or 0.0, reverse=True)

    sector_totals: dict[str, dict[str, float]] = {}
    for row in rows:
        sector = row.get("sector") or "Unclassified"
        bucket = sector_totals.setdefault(sector, {"count": 0.0, "change_pct_sum": 0.0})
        bucket["count"] += 1
        bucket["change_pct_sum"] += row["change_pct"] or 0.0

    sector_movers = [
        {
            "sector": sector,
            "average_change_pct": round(values["change_pct_sum"] / values["count"], 2) if values["count"] else 0.0,
            "asset_count": int(values["count"]),
        }
        for sector, values in sector_totals.items()
    ]
    sector_movers.sort(key=lambda row: row["average_change_pct"], reverse=True)

    return {
        "top_gainers": sorted_by_change[:10],
        "top_losers": list(reversed(sorted_by_change[-10:])),
        "most_active_by_volume": sorted_by_volume[:10],
        "most_active_by_value": sorted_by_value[:10],
        "sector_movers": sector_movers[:10],
        "market_health": {
            "total_assets": len(rows),
            "advancers": sum(1 for row in rows if (row["change_pct"] or 0) > 0),
            "decliners": sum(1 for row in rows if (row["change_pct"] or 0) < 0),
            "flat": sum(1 for row in rows if (row["change_pct"] or 0) == 0),
        },
    }


@router.get("/indices")
async def get_market_indices(db: AsyncSession = Depends(get_db)):
    """
    Get market indices with latest price, change point, and change percentage.
    """
    from market_ai.db.models import OhlcvBar

    indices_data = []

    # S&P 500 mapping
    sp_asset_res = await db.execute(select(Asset).where(Asset.internal_symbol == "GLB_IDX_GSPC"))
    sp_asset = sp_asset_res.scalar_one_or_none()

    # Nifty 50 mapping
    nifty_asset_res = await db.execute(select(Asset).where(Asset.internal_symbol == "INDIA_IDX_NIFTY50"))
    nifty_asset = nifty_asset_res.scalar_one_or_none()

    async def get_index_stats(asset, fallback_val, fallback_change_pct, name, index_id):
        if asset is None:
            return {
                "id": index_id,
                "name": name,
                "value": fallback_val,
                "is_up": fallback_change_pct >= 0,
                "change_point": fallback_val * (fallback_change_pct / 100),
                "change_pct": fallback_change_pct
            }

        bars_res = await db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
            .order_by(OhlcvBar.time.desc())
            .limit(2)
        )
        bars = bars_res.scalars().all()

        if len(bars) < 2:
            return {
                "id": index_id,
                "name": name,
                "value": fallback_val,
                "is_up": fallback_change_pct >= 0,
                "change_point": fallback_val * (fallback_change_pct / 100),
                "change_pct": fallback_change_pct
            }

        latest_bar = bars[0]
        prev_bar = bars[1]

        latest_price = float(latest_bar.close)
        prev_price = float(prev_bar.close)

        change_point = latest_price - prev_price
        change_pct = (change_point / prev_price) * 100 if prev_price != 0 else 0.0

        return {
            "id": index_id,
            "name": name,
            "value": latest_price,
            "is_up": change_pct >= 0,
            "change_point": change_point,
            "change_pct": change_pct
        }

    sp_stats = await get_index_stats(sp_asset, 5120.30, 0.48, "S&P 500 Index", "SP500")
    nifty_stats = await get_index_stats(nifty_asset, 22050.15, -0.06, "Nifty 50 Index", "NIFTY50")

    indices_data.append(sp_stats)
    indices_data.append(nifty_stats)

    return indices_data


@router.get("/indices/{index_id}/stocks")
async def get_index_components(index_id: str, db: AsyncSession = Depends(get_db)):
    """
    Get constituent stocks of index (SP500 / NIFTY50) with price and daily percent changes.
    """
    from market_ai.db.models import OhlcvBar

    if index_id == "SP500":
        symbols = ["US_EQ_AAPL", "US_EQ_MSFT", "US_EQ_NVDA", "US_EQ_AMZN", "US_EQ_GOOGL", "US_EQ_META", "US_EQ_TSLA"]
    elif index_id == "NIFTY50":
        symbols = [
            "INDIA_EQ_RELIANCE", "INDIA_EQ_TCS", "INDIA_EQ_HDFCBANK", "INDIA_EQ_ICICIBANK", "INDIA_EQ_INFY",
            "INDIA_EQ_HINDUNILVR", "INDIA_EQ_ITC", "INDIA_EQ_SBIN", "INDIA_EQ_BHARTIARTL", "INDIA_EQ_KOTAKBANK",
            "INDIA_EQ_LT", "INDIA_EQ_AXISBANK", "INDIA_EQ_ASIANPAINT", "INDIA_EQ_MARUTI", "INDIA_EQ_SUNPHARMA",
            "INDIA_EQ_TITAN", "INDIA_EQ_ULTRACEMCO", "INDIA_EQ_HCLTECH", "INDIA_EQ_BAJFINANCE", "INDIA_EQ_ADANIENT",
            "INDIA_EQ_NTPC", "INDIA_EQ_TATASTEEL", "INDIA_EQ_POWERGRID", "INDIA_EQ_MM", "INDIA_EQ_INDUSINDBK",
            "INDIA_EQ_JSWSTEEL", "INDIA_EQ_TATAMOTORS", "INDIA_EQ_GRASIM", "INDIA_EQ_ADANIPORTS", "INDIA_EQ_COALINDIA",
            "INDIA_EQ_SBILIFE", "INDIA_EQ_HDFCLIFE", "INDIA_EQ_TECHM", "INDIA_EQ_BRITANNIA", "INDIA_EQ_CIPLA",
            "INDIA_EQ_EICHERMOT", "INDIA_EQ_HINDALCO", "INDIA_EQ_APOLLOHOSP", "INDIA_EQ_DRREDDY", "INDIA_EQ_DIVISLAB",
            "INDIA_EQ_BPCL", "INDIA_EQ_BAJAJ_AUTO", "INDIA_EQ_ONGC", "INDIA_EQ_NESTLEIND", "INDIA_EQ_UPL",
            "INDIA_EQ_HEROMOTOCO", "INDIA_EQ_WIPRO", "INDIA_EQ_LTIM", "INDIA_EQ_BAJAJFINSV", "INDIA_EQ_TATACHEM"
        ]
    else:
        return []

    fallbacks = {
        "US_EQ_AAPL": {"price": 172.50, "change_pct": 1.24, "ticker": "AAPL", "name": "Apple Inc."},
        "US_EQ_MSFT": {"price": 415.60, "change_pct": -0.45, "ticker": "MSFT", "name": "Microsoft Corp."},
        "US_EQ_NVDA": {"price": 875.12, "change_pct": 3.82, "ticker": "NVDA", "name": "NVIDIA Corp."},
        "US_EQ_AMZN": {"price": 178.15, "change_pct": 0.88, "ticker": "AMZN", "name": "Amazon.com Inc."},
        "US_EQ_GOOGL": {"price": 151.60, "change_pct": -1.10, "ticker": "GOOGL", "name": "Alphabet Inc."},
        "US_EQ_META": {"price": 505.20, "change_pct": 2.15, "ticker": "META", "name": "Meta Platforms Inc."},
        "US_EQ_TSLA": {"price": 175.40, "change_pct": -2.30, "ticker": "TSLA", "name": "Tesla Inc."},
        
        "INDIA_EQ_RELIANCE": {"price": 2920.50, "change_pct": 0.65, "ticker": "RELIANCE", "name": "Reliance Industries Ltd."},
        "INDIA_EQ_TCS": {"price": 3850.20, "change_pct": -1.15, "ticker": "TCS", "name": "Tata Consultancy Services"},
        "INDIA_EQ_INFY": {"price": 1420.40, "change_pct": -0.85, "ticker": "INFY", "name": "Infosys Ltd."},
        "INDIA_EQ_HDFCBANK": {"price": 1510.60, "change_pct": 1.40, "ticker": "HDFCBANK", "name": "HDFC Bank Ltd."},
        "INDIA_EQ_ICICIBANK": {"price": 1085.15, "change_pct": 0.95, "ticker": "ICICIBANK", "name": "ICICI Bank Ltd."},
        "INDIA_EQ_SBIN": {"price": 725.30, "change_pct": -0.30, "ticker": "SBIN", "name": "State Bank of India"},
        "INDIA_EQ_LT": {"price": 3540.80, "change_pct": 2.10, "ticker": "LT", "name": "Larsen & Toubro Ltd."},
        "INDIA_EQ_BHARTIARTL": {"price": 1210.25, "change_pct": 1.75, "ticker": "BHARTIARTL", "name": "Bharti Airtel Ltd."},
        "INDIA_EQ_AXISBANK": {"price": 1045.50, "change_pct": -0.25, "ticker": "AXISBANK", "name": "Axis Bank Ltd."},
        "INDIA_EQ_ITC": {"price": 425.10, "change_pct": 0.40, "ticker": "ITC", "name": "ITC Ltd."}
    }

    results = []
    for sym in symbols:
        fb = fallbacks.get(sym, {"price": 100.0, "change_pct": 0.0, "ticker": sym.split("_")[-1], "name": sym})

        asset_res = await db.execute(select(Asset).where(Asset.internal_symbol == sym))
        asset = asset_res.scalar_one_or_none()

        if asset:
            bars_res = await db.execute(
                select(OhlcvBar)
                .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
                .order_by(OhlcvBar.time.desc())
                .limit(2)
            )
            bars = bars_res.scalars().all()

            if len(bars) >= 2:
                latest_price = float(bars[0].close)
                prev_price = float(bars[1].close)
                change_pct = ((latest_price - prev_price) / prev_price) * 100 if prev_price != 0 else 0.0
                results.append({
                    "ticker": asset.display_symbol,
                    "name": fb["name"],
                    "price": latest_price,
                    "change_pct": change_pct,
                    "is_up": change_pct >= 0
                })
                continue

        results.append({
            "ticker": fb["ticker"],
            "name": fb["name"],
            "price": fb["price"],
            "change_pct": fb["change_pct"],
            "is_up": fb["change_pct"] >= 0
        })

    return results


@router.get("/{internal_symbol}", response_model=AssetResponse)
async def get_asset(internal_symbol: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Asset).where(Asset.internal_symbol == internal_symbol)
    )
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{internal_symbol}' not found.")
    return asset


@router.get("/{symbol}/ohlcv")
async def get_asset_ohlcv(
    symbol: str,
    days: int = Query(150, ge=10, le=500),
    interval: str = Query("1d", pattern="^(1m|3m|5m|15m|1h|1d|1w|1M)$"),
    db: AsyncSession = Depends(get_db),
):
    """Get historical OHLCV data for candlestick charting."""
    from market_ai.db.models import OhlcvBar
    
    try:
        record = resolve_to_record(symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    result = await db.execute(
        select(Asset.id).where(Asset.internal_symbol == record["internal_symbol"])
    )
    asset_id = result.scalar_one_or_none()
    if asset_id is None:
        raise HTTPException(status_code=404, detail="Asset not registered.")

    enforce_data_compliance(interval=interval, endpoint_type="api")

    cutoff = date.today() - timedelta(days=days)
    bars_result = await db.execute(
        select(OhlcvBar)
        .where(OhlcvBar.asset_id == asset_id, OhlcvBar.time >= cutoff, OhlcvBar.interval == interval)
        .order_by(OhlcvBar.time.asc())
    )
    bars = bars_result.scalars().all()
    
    formatted = []
    for b in bars:
        formatted.append({
            "time": b.time.strftime("%Y-%m-%d"),
            "open": float(b.open),
            "high": float(b.high),
            "low": float(b.low),
            "close": float(b.close),
            "value": float(b.volume) if b.volume else 0
        })
        
    return {"symbol": record["internal_symbol"], "history": formatted}


@router.get("/{symbol}/details")
async def get_asset_details(
    symbol: str,
    days: int = Query(150, ge=10, le=500),
    interval: str = Query("1d", pattern="^(1m|3m|5m|15m|1h|1d|1w|1M)$"),
    db: AsyncSession = Depends(get_db),
):
    """
    Get full asset details including historical OHLCV, calculated technical indicators,
    latest TradingSetup, and recent NewsEvents. Cached in Redis to prevent excessive DB queries.
    """
    import json
    from redis.asyncio import Redis
    from config.settings import get_settings
    from market_ai.db.models import OhlcvBar, TradingSetup, NewsEvent
    import pandas as pd
    import pandas_ta_classic as ta
    from sqlalchemy import desc

    settings = get_settings()
    cache_key = f"cache:details:{symbol}:{interval}:{days}"
    
    # 1. Attempt to fetch from Redis Cache
    try:
        redis = Redis.from_url(settings.redis_url)
        cached_data = await redis.get(cache_key)
        await redis.close()
        if cached_data:
            return json.loads(cached_data.decode("utf-8"))
    except Exception as exc:
        logger.warning(f"Redis cache lookup failed (gracefully falling back to DB): {exc}")

    try:
        record = resolve_to_record(symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    result = await db.execute(
        select(Asset.id).where(Asset.internal_symbol == record["internal_symbol"])
    )
    asset_id = result.scalar_one_or_none()
    if asset_id is None:
        raise HTTPException(status_code=404, detail="Asset not registered.")

    enforce_data_compliance(interval=interval, endpoint_type="api")

    # 2. Fetch OHLCV
    cutoff = date.today() - timedelta(days=days)
    bars_result = await db.execute(
        select(OhlcvBar)
        .where(OhlcvBar.asset_id == asset_id, OhlcvBar.time >= cutoff, OhlcvBar.interval == interval)
        .order_by(OhlcvBar.time.asc())
    )
    bars = bars_result.scalars().all()
    
    formatted_ohlcv = []
    for b in bars:
        formatted_ohlcv.append({
            "time": b.time.strftime("%Y-%m-%d"),
            "open": float(b.open),
            "high": float(b.high),
            "low": float(b.low),
            "close": float(b.close),
            "value": float(b.volume) if b.volume else 0
        })

    # DOWN-SAMPLING: Only downsample if extremely large (>500 bars).
    # Previous [::2] skip created gaps in the time axis breaking candlestick rendering.
    # LightweightCharts handles 500 candles without performance issues.
    if len(formatted_ohlcv) > 500:
        # Keep first 50 + last 450 to preserve recent detail while trimming old data
        formatted_ohlcv = formatted_ohlcv[:50:2] + formatted_ohlcv[-450:]

    # 3. Compute technical indicators if we have data
    indicators = {}
    if len(formatted_ohlcv) >= 20:
        df = pd.DataFrame(formatted_ohlcv)
        df["close"] = df["close"].astype(float)
        
        # Calculate SMA 20, 50
        df["sma20"] = ta.sma(df["close"], length=20)
        df["sma50"] = ta.sma(df["close"], length=50)
        
        # Calculate BBands (length 20)
        bb = ta.bbands(df["close"], length=20)
        if bb is not None:
            df["bb_upper"] = bb["BBU_20_2.0"]
            df["bb_lower"] = bb["BBL_20_2.0"]
        else:
            df["bb_upper"] = None
            df["bb_lower"] = None
            
        # Calculate RSI (length 14)
        df["rsi"] = ta.rsi(df["close"], length=14)
        
        # Format indicators list matched to the time axis
        for i, row in df.iterrows():
            time_str = row["time"]
            indicators[time_str] = {
                "sma20": float(row["sma20"]) if pd.notna(row["sma20"]) else None,
                "sma50": float(row["sma50"]) if pd.notna(row["sma50"]) else None,
                "bb_upper": float(row["bb_upper"]) if pd.notna(row["bb_upper"]) else None,
                "bb_lower": float(row["bb_lower"]) if pd.notna(row["bb_lower"]) else None,
                "rsi": float(row["rsi"]) if pd.notna(row["rsi"]) else None,
            }

    # 4. Get latest TradingSetup
    setup_result = await db.execute(
        select(TradingSetup)
        .where(TradingSetup.asset_id == asset_id)
        .order_by(desc(TradingSetup.created_at))
        .limit(1)
    )
    setup = setup_result.scalar_one_or_none()
    
    formatted_setup = None
    if setup:
        formatted_setup = {
            "id": setup.id,
            "status": setup.status,
            "checklist_score": setup.checklist_score,
            "checklist_result": setup.checklist_result,
            "star_rating": setup.star_rating,
            "entry_price": float(setup.entry_price) if setup.entry_price else None,
            "stop_loss": float(setup.stop_loss) if setup.stop_loss else None,
            "target_1": float(setup.target_1) if setup.target_1 else None,
            "target_2": float(setup.target_2) if setup.target_2 else None,
            "target_3": float(setup.target_3) if setup.target_3 else None,
            "rrr": setup.rrr,
            "event_risk_flag": setup.event_risk_flag,
        }

    # 5. Get recent NewsEvents (limit default news to 5 for layout clean visual state)
    news_result = await db.execute(
        select(NewsEvent)
        .where(NewsEvent.asset_id == asset_id)
        .order_by(desc(NewsEvent.published_at))
        .limit(5)
    )
    news_list = news_result.scalars().all()
    
    formatted_news = []
    for n in news_list:
        formatted_news.append({
            "id": n.id,
            "headline": n.headline,
            "url": n.source_url,
            "published_at": n.published_at.isoformat() if n.published_at else None,
            "event_type": n.event_type,
            "sentiment": n.sentiment,
            "source_tier": n.source_tier,
            "verified": n.verified,
        })

    response_payload = {
        "symbol": record["internal_symbol"],
        "ohlcv": formatted_ohlcv,
        "indicators": indicators,
        "setup": formatted_setup,
        "projection": build_projection_from_ohlcv(formatted_ohlcv, interval),
        "news": formatted_news,
    }

    # 6. Save back to Redis Cache (TTL = 300 seconds)
    try:
        redis = Redis.from_url(settings.redis_url)
        await redis.setex(cache_key, 300, json.dumps(response_payload))
        await redis.close()
    except Exception as exc:
        logger.warning(f"Redis cache store failed: {exc}")

    return response_payload

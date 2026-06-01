"""Chart workspace router for chart data, layouts, and drawings."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import pandas as pd
import pandas_ta_classic as ta
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.data.assets.asset_resolver import AssetNotFoundError, resolve_to_record
from market_ai.data.compliance import enforce_data_compliance
from market_ai.db.models import Asset, ChartAnnotation, OhlcvBar, User, UserPreference
from market_ai.db.session import get_db
from market_ai.security.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter()


class ChartLayoutSaveRequest(BaseModel):
    layout_name: str = Field(..., min_length=1, max_length=64)
    saved_layout: dict


class ChartAnnotationCreateRequest(BaseModel):
    annotation_type: str = Field(..., min_length=1, max_length=64)
    annotation_date: datetime | None = None
    value: float | None = None
    label: str | None = Field(default=None, max_length=128)
    extra_data: dict | None = None


def _chart_timeframes() -> list[str]:
    return ["1s", "1m", "3m", "5m", "15m", "30m", "1h", "1d", "1w", "1M"]


def _chart_types() -> list[str]:
    return ["candlestick", "line", "bar", "heikin_ashi", "area", "hollow_candle", "renko", "baseline"]


async def _load_asset(db: AsyncSession, symbol: str) -> Asset:
    try:
        record = resolve_to_record(symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    result = await db.execute(select(Asset).where(Asset.internal_symbol == record["internal_symbol"]))
    asset = result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"Asset '{record['internal_symbol']}' not found.")
    return asset


async def _load_chart_bars(db: AsyncSession, asset_id: int, interval: str, days: int) -> list[dict]:
    enforce_data_compliance(interval=interval, endpoint_type="api")
    cutoff = date.today() - timedelta(days=days)
    result = await db.execute(
        select(OhlcvBar)
        .where(OhlcvBar.asset_id == asset_id, OhlcvBar.time >= cutoff, OhlcvBar.interval == interval)
        .order_by(OhlcvBar.time.asc())
    )
    bars = result.scalars().all()
    formatted = []
    for bar in bars:
        formatted.append(
            {
                "time": bar.time.isoformat(),
                "open": float(bar.open),
                "high": float(bar.high),
                "low": float(bar.low),
                "close": float(bar.close),
                "value": float(bar.volume) if bar.volume else 0,
            }
        )
    return formatted


def _calculate_indicators(history: list[dict]) -> dict[str, list[dict]]:
    if len(history) < 20:
        return {}

    frame = pd.DataFrame(history)
    frame["time"] = pd.to_datetime(frame["time"], utc=True)
    frame = frame.set_index("time")
    frame["close"] = frame["close"].astype(float)
    frame["volume"] = frame["value"].astype(float)

    frame["sma20"] = ta.sma(frame["close"], length=20)
    frame["ema20"] = ta.ema(frame["close"], length=20)
    frame["rsi14"] = ta.rsi(frame["close"], length=14)
    # Strip timezone before VWAP: pandas-ta uses PeriodIndex which drops tz info.
    # Convert to tz-naive UTC explicitly to suppress the UserWarning.
    _tz_naive = frame.copy()
    _tz_naive.index = _tz_naive.index.tz_localize(None)
    frame["vwap"] = ta.vwap(_tz_naive["high"], _tz_naive["low"], _tz_naive["close"], _tz_naive["volume"])
    frame["macd"] = ta.macd(frame["close"])["MACD_12_26_9"] if ta.macd(frame["close"]) is not None else None
    bbands = ta.bbands(frame["close"], length=20)
    adx = ta.adx(frame["high"], frame["low"], frame["close"])
    stoch = ta.stoch(frame["high"], frame["low"], frame["close"])

    indicators: dict[str, list[dict]] = {
        "sma20": [],
        "ema20": [],
        "rsi14": [],
        "vwap": [],
        "macd": [],
        "bollinger_bands": [],
        "adx": [],
        "stochastic": [],
        "obv": [],
    }

    obv = ta.obv(frame["close"], frame["volume"])
    for position, (idx, row) in enumerate(frame.iterrows()):
        timestamp = idx.isoformat()
        if pd.notna(row["sma20"]):
            indicators["sma20"].append({"time": timestamp, "value": float(row["sma20"])})
        if pd.notna(row["ema20"]):
            indicators["ema20"].append({"time": timestamp, "value": float(row["ema20"])})
        if pd.notna(row["rsi14"]):
            indicators["rsi14"].append({"time": timestamp, "value": float(row["rsi14"])})
        if pd.notna(row["vwap"]):
            indicators["vwap"].append({"time": timestamp, "value": float(row["vwap"])})
        if pd.notna(row["macd"]):
            indicators["macd"].append({"time": timestamp, "value": float(row["macd"])})
        if bbands is not None and position < len(bbands):
            if pd.notna(bbands.iloc[position].get("BBU_20_2.0", None)):
                indicators["bollinger_bands"].append(
                    {
                        "time": timestamp,
                        "upper": float(bbands.iloc[position]["BBU_20_2.0"]),
                        "lower": float(bbands.iloc[position]["BBL_20_2.0"]),
                        "mid": float(bbands.iloc[position]["BBM_20_2.0"]),
                    }
                )
        if adx is not None and position < len(adx) and pd.notna(adx.iloc[position].get("ADX_14", None)):
            indicators["adx"].append({"time": timestamp, "value": float(adx.iloc[position]["ADX_14"])})
        if stoch is not None and position < len(stoch) and pd.notna(stoch.iloc[position].get("STOCHk_14_3_3", None)):
            indicators["stochastic"].append(
                {
                    "time": timestamp,
                    "k": float(stoch.iloc[position]["STOCHk_14_3_3"]),
                    "d": float(stoch.iloc[position]["STOCHd_14_3_3"]),
                }
            )
        if obv is not None and position < len(obv) and pd.notna(obv.iloc[position]):
            indicators["obv"].append({"time": timestamp, "value": float(obv.iloc[position])})

    return indicators


async def _load_annotations(db: AsyncSession, asset_id: int, days: int) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(ChartAnnotation)
        .where(ChartAnnotation.asset_id == asset_id, ChartAnnotation.annotation_date >= cutoff)
        .order_by(desc(ChartAnnotation.annotation_date))
    )
    annotations = result.scalars().all()
    return [
        {
            "id": annotation.id,
            "annotation_date": annotation.annotation_date.isoformat(),
            "annotation_type": annotation.annotation_type,
            "value": float(annotation.value) if annotation.value is not None else None,
            "label": annotation.label,
            "extra_data": annotation.extra_data or {},
        }
        for annotation in annotations
    ]


@router.get("/{symbol}/workspace")
async def get_chart_workspace(
    symbol: str,
    days: int = Query(150, ge=10, le=500),
    interval: str = Query("1d", pattern="^(1s|1m|3m|5m|15m|30m|1h|1d|1w|1M)$"),
    chart_type: str = Query("candlestick", pattern="^(candlestick|line|bar|heikin_ashi|area|hollow_candle|renko|baseline)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await _load_asset(db, symbol)
    history = await _load_chart_bars(db, asset.id, interval, days)
    indicators = _calculate_indicators(history)
    annotations = await _load_annotations(db, asset.id, days)

    pref_res = await db.execute(select(UserPreference).where(UserPreference.user_id == current_user.id))
    preference = pref_res.scalar_one_or_none()

    return {
        "symbol": asset.internal_symbol,
        "display_symbol": asset.display_symbol,
        "chart_type": chart_type,
        "interval": interval,
        "available_chart_types": _chart_types(),
        "available_timeframes": _chart_timeframes(),
        "history": history,
        "indicators": indicators,
        "annotations": annotations,
        "saved_layout": (preference.saved_layout if preference and preference.saved_layout else {}),
        "default_chart_timeframe": preference.default_chart_timeframe if preference else "1d",
        "theme": preference.theme if preference else "light",
    }


@router.get("/layouts/current")
async def get_current_chart_layout(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(UserPreference).where(UserPreference.user_id == current_user.id))
    preference = result.scalar_one_or_none()
    return {"saved_layout": preference.saved_layout if preference and preference.saved_layout else {}}


@router.post("/layouts/current")
async def save_chart_layout(
    payload: ChartLayoutSaveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(UserPreference).where(UserPreference.user_id == current_user.id))
    preference = result.scalar_one_or_none()
    if preference is None:
        preference = UserPreference(user_id=current_user.id)
        db.add(preference)

    preference.saved_layout = payload.saved_layout
    await db.commit()
    return {"status": "success", "layout_name": payload.layout_name, "saved_layout": payload.saved_layout}


@router.post("/{symbol}/annotations")
async def create_chart_annotation(
    symbol: str,
    payload: ChartAnnotationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await _load_asset(db, symbol)
    annotation = ChartAnnotation(
        asset_id=asset.id,
        annotation_date=payload.annotation_date or datetime.now(timezone.utc),
        annotation_type=payload.annotation_type,
        value=payload.value,
        label=payload.label,
        extra_data=payload.extra_data or {},
    )
    db.add(annotation)
    await db.commit()
    await db.refresh(annotation)
    return {
        "status": "success",
        "annotation": {
            "id": annotation.id,
            "asset_id": annotation.asset_id,
            "annotation_type": annotation.annotation_type,
            "annotation_date": annotation.annotation_date.isoformat(),
            "value": float(annotation.value) if annotation.value is not None else None,
            "label": annotation.label,
            "extra_data": annotation.extra_data or {},
        },
    }


@router.get("/{symbol}/annotations")
async def list_chart_annotations(
    symbol: str,
    days: int = Query(365, ge=1, le=3650),
    db: AsyncSession = Depends(get_db),
):
    asset = await _load_asset(db, symbol)
    annotations = await _load_annotations(db, asset.id, days)
    return {"symbol": asset.internal_symbol, "annotations": annotations}
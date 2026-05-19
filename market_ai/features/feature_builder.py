"""
Feature builder — orchestrates technical, macro, and sentiment features
into a single wide feature DataFrame per asset.

Output is written to the `features` table as (asset_id, feature_date, feature_name, value) rows.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Optional

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func
from sqlalchemy.dialects.postgresql import insert as pg_insert

from market_ai.db.models import Asset, OhlcvBar, Feature, TechnicalIndicator
from market_ai.features.technical import compute_indicators

logger = logging.getLogger(__name__)


class FeatureBuilder:
    """Builds and persists feature rows for a single asset."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def build_and_store(
        self,
        asset: Asset,
        lookback_days: int = 400,
        overwrite: bool = False,
    ) -> int:
        """
        Build technical features for `asset` and write to the features table.

        Parameters
        ----------
        asset         : Asset ORM object
        lookback_days : how many calendar days of OHLCV bars to load
        overwrite     : if True, delete existing feature rows before inserting

        Returns
        -------
        int — number of feature rows inserted
        """
        since = date.today() - timedelta(days=lookback_days)

        # Load OHLCV bars
        result = await self.db.execute(
            select(OhlcvBar)
            .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
            .where(OhlcvBar.time >= since)
            .order_by(OhlcvBar.time.asc())
        )
        bars = result.scalars().all()

        if not bars:
            logger.warning("No OHLCV bars for %s — skipping feature build", asset.internal_symbol)
            return 0

        # Build DataFrame
        df = pd.DataFrame(
            [
                {
                    "time": b.time,
                    "open": float(b.open) if b.open else None,
                    "high": float(b.high) if b.high else None,
                    "low": float(b.low) if b.low else None,
                    "close": float(b.close) if b.close else None,
                    "volume": float(b.volume) if b.volume else None,
                }
                for b in bars
            ]
        )
        df = df.set_index("time")
        df.index = pd.to_datetime(df.index, utc=True)

        # Compute technical indicators
        df = compute_indicators(df, asset_type=asset.asset_type)
        return await self._persist_technical_indicators(asset.id, df, timeframe="1d")

        # Drop OHLCV columns — store only derived features
        feature_cols = [c for c in df.columns if c not in ("open", "high", "low", "close", "volume")]
        feature_df = df[feature_cols].dropna(how="all")

        if feature_df.empty:
            logger.warning("No features computed for %s", asset.internal_symbol)
            return 0

        if overwrite:
            await self.db.execute(
                delete(Feature).where(Feature.asset_id == asset.id)
            )
            await self.db.commit()

        # Bulk upsert. The pipeline can invoke this stage repeatedly, so
        # feature rows are keyed by asset/date/name and updated in place.
        rows = []
        for ts, row in feature_df.iterrows():
            for feature_name, value in row.items():
                if pd.notna(value):
                    rows.append(
                        {
                            "asset_id": asset.id,
                            "feature_date": ts.to_pydatetime(),
                            "feature_name": str(feature_name),
                            "value": float(value),
                        }
                    )

        chunk_size = 1000
        inserted = 0
        for i in range(0, len(rows), chunk_size):
            chunk = rows[i : i + chunk_size]
            stmt = pg_insert(Feature.__table__).values(chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=["asset_id", "feature_date", "feature_name"],
                set_={"value": stmt.excluded.value, "computed_at": func.now()},
            )
            result = await self.db.execute(stmt)
            await self.db.commit()
            inserted += result.rowcount or len(chunk)

        logger.info(
            "Feature build complete: %s — %d rows inserted",
            asset.internal_symbol, inserted,
        )
        return inserted

    async def load_wide(
        self,
        asset: Asset,
        since: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        Load features from DB and pivot to a wide DataFrame.

        Returns
        -------
        pd.DataFrame  — index: feature_date, columns: feature_name, values: float
        """
        stmt = select(TechnicalIndicator).where(TechnicalIndicator.asset_id == asset.id)
        if since:
            stmt = stmt.where(TechnicalIndicator.indicator_date >= since)
        stmt = stmt.order_by(TechnicalIndicator.indicator_date.asc())

        result = await self.db.execute(stmt)
        rows = result.scalars().all()

        if not rows:
            return pd.DataFrame()

        records = [
            {"feature_date": r.indicator_date, "feature_name": r.name, "value": r.value}
            for r in rows
        ]
        df = pd.DataFrame(records)
        wide = df.pivot_table(index="feature_date", columns="feature_name", values="value", aggfunc="last")
        wide.index = pd.to_datetime(wide.index, utc=True)
        wide.columns.name = None
        return wide

    async def _persist_technical_indicators(
        self,
        asset_id: int,
        df: pd.DataFrame,
        timeframe: str = "1d",
    ) -> int:
        """Persist computed technical indicator columns for signal/setup engines."""
        indicator_cols = [c for c in df.columns if c not in ("open", "high", "low", "volume")]
        rows = []
        for ts, row in df[indicator_cols].iterrows():
            for name, value in row.items():
                if pd.notna(value):
                    rows.append(
                        {
                            "asset_id": asset_id,
                            "indicator_date": ts.to_pydatetime(),
                            "name": str(name),
                            "value": float(value),
                            "timeframe": timeframe,
                            "available": True,
                        }
                    )

        if not rows:
            return 0

        inserted = 0
        chunk_size = 1000
        for i in range(0, len(rows), chunk_size):
            chunk = rows[i : i + chunk_size]
            stmt = pg_insert(TechnicalIndicator.__table__).values(chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=["asset_id", "indicator_date", "name", "timeframe"],
                set_={"value": stmt.excluded.value, "available": stmt.excluded.available},
            )
            result = await self.db.execute(stmt)
            inserted += result.rowcount or len(chunk)
        await self.db.commit()
        return inserted

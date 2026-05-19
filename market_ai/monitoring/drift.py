"""
Feature drift detection — PSI and KL divergence.

PSI thresholds (industry standard):
  < 0.10  — stable            (no action)
  0.10–0.20 — moderate shift  (WARN)
  > 0.20  — significant drift (ALERT)

Usage
-----
    detector = DriftDetector()
    report = await detector.check_asset(asset_id=1, db=db)
    # {"asset_id": 1, "drift_flags": ["rsi_14:0.23"], "max_psi": 0.23, "alert": True}
"""

from __future__ import annotations

import logging
import math
from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Feature

logger = logging.getLogger(__name__)

PSI_WARN    = 0.10
PSI_ALERT   = 0.20
BINS        = 10


class DriftDetector:
    """Computes PSI and KL divergence on feature distributions."""

    @staticmethod
    def compute_psi(baseline: pd.Series, current: pd.Series, bins: int = BINS) -> float:
        """
        Population Stability Index between two distributions.

        Returns 0.0 if either series is empty or all values are identical.
        """
        baseline = baseline.dropna()
        current  = current.dropna()
        if baseline.empty or current.empty:
            return 0.0
        if baseline.std() == 0 and current.std() == 0:
            return 0.0

        # Build bins from baseline
        _, edges = np.histogram(baseline, bins=bins)
        edges[0]  -= 1e-9   # include minimum
        edges[-1] += 1e-9   # include maximum

        base_counts, _ = np.histogram(baseline, bins=edges)
        curr_counts, _ = np.histogram(current,  bins=edges)

        base_pct = base_counts / len(baseline)
        curr_pct = curr_counts / len(current)

        # Replace zeros to avoid log(0)
        base_pct = np.where(base_pct == 0, 1e-6, base_pct)
        curr_pct = np.where(curr_pct == 0, 1e-6, curr_pct)

        psi = float(np.sum((curr_pct - base_pct) * np.log(curr_pct / base_pct)))
        return round(abs(psi), 6)

    @staticmethod
    def compute_kl(baseline: pd.Series, current: pd.Series, bins: int = BINS) -> float:
        """KL divergence D_KL(current || baseline)."""
        baseline = baseline.dropna()
        current  = current.dropna()
        if baseline.empty or current.empty:
            return 0.0

        _, edges = np.histogram(baseline, bins=bins)
        edges[0]  -= 1e-9
        edges[-1] += 1e-9

        base_counts, _ = np.histogram(baseline, bins=edges)
        curr_counts, _ = np.histogram(current,  bins=edges)

        base_pct = base_counts / max(len(baseline), 1)
        curr_pct = curr_counts / max(len(current), 1)

        base_pct = np.where(base_pct == 0, 1e-6, base_pct)
        curr_pct = np.where(curr_pct == 0, 1e-6, curr_pct)

        kl = float(np.sum(curr_pct * np.log(curr_pct / base_pct)))
        return round(abs(kl), 6)

    async def check_asset(
        self,
        asset_id: int,
        db: AsyncSession,
        lookback_days: int = 30,
        reference_days: int = 90,
    ) -> dict:
        """
        Compare recent (lookback_days) vs reference (reference_days) feature
        distributions for an asset.

        Returns
        -------
        dict:
            asset_id, feature_psi (dict), drift_flags (list of "name:psi"),
            max_psi, alert (bool)
        """
        today = date.today()
        recent_start    = today - timedelta(days=lookback_days)
        reference_start = today - timedelta(days=reference_days + lookback_days)
        reference_end   = today - timedelta(days=lookback_days)

        # Load recent window
        recent_result = await db.execute(
            select(Feature)
            .where(
                Feature.asset_id == asset_id,
                Feature.feature_date >= recent_start,
            )
            .order_by(Feature.feature_date.asc())
        )
        recent_rows = recent_result.scalars().all()

        # Load reference window
        ref_result = await db.execute(
            select(Feature)
            .where(
                Feature.asset_id == asset_id,
                Feature.feature_date >= reference_start,
                Feature.feature_date < reference_end,
            )
            .order_by(Feature.feature_date.asc())
        )
        ref_rows = ref_result.scalars().all()

        if not recent_rows or not ref_rows:
            return {
                "asset_id": asset_id,
                "feature_psi": {},
                "drift_flags": [],
                "max_psi": 0.0,
                "alert": False,
                "status": "insufficient_data",
            }

        # Pivot to wide DataFrames
        def to_wide(rows) -> pd.DataFrame:
            records = [{"feature_date": r.feature_date, "feature_name": r.feature_name, "value": r.value} for r in rows]
            df = pd.DataFrame(records)
            return df.pivot_table(index="feature_date", columns="feature_name", values="value", aggfunc="last")

        recent_df = to_wide(recent_rows)
        ref_df    = to_wide(ref_rows)

        common_features = set(recent_df.columns) & set(ref_df.columns)
        feature_psi: dict[str, float] = {}
        drift_flags: list[str] = []

        for feat in sorted(common_features):
            psi = self.compute_psi(ref_df[feat], recent_df[feat])
            feature_psi[feat] = psi
            if psi >= PSI_WARN:
                drift_flags.append(f"{feat}:{psi:.4f}")

        max_psi = max(feature_psi.values(), default=0.0)
        alert   = max_psi >= PSI_ALERT

        return {
            "asset_id": asset_id,
            "feature_psi": feature_psi,
            "drift_flags": drift_flags,
            "max_psi": round(max_psi, 6),
            "alert": alert,
        }

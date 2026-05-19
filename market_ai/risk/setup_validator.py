"""
Setup Risk Validator.
Validates TradingSetups against Phase 13 risk rules and simulates position sizing.
"""

from __future__ import annotations

import logging
from typing import Optional, Dict, Any

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import TradingSetup, DataQualityCheck, CorporateAction, OhlcvBar

logger = logging.getLogger(__name__)

class SetupRiskValidator:
    """
    Validates a TradingSetup and calculates the recommended position size.
    """
    def __init__(
        self, 
        db: AsyncSession, 
        account_size: float = 100000.0, 
        max_risk_pct: float = 0.02,
        min_avg_volume: float = 50000.0,  # Minimum 20-day average volume in units
        min_rrr: float = 1.5
    ):
        self.db = db
        self.account_size = account_size
        self.max_risk_pct = max_risk_pct
        self.min_avg_volume = min_avg_volume
        self.min_rrr = min_rrr

    async def validate_and_size(self, setup: TradingSetup) -> bool:
        """
        Runs validation rules. If valid, calculates position size and returns True.
        If invalid, updates setup.status to 'rejected' and returns False.
        """
        # 1. Reject if essential fields are missing
        if not setup.entry_price or not setup.stop_loss or not setup.target_1:
            setup.status = "rejected"
            setup.invalidation_text = "Missing entry, stop loss, or target."
            return False

        entry = float(setup.entry_price)
        sl = float(setup.stop_loss)
        target = float(setup.target_1)

        # 2. Reject if RRR is mechanically invalid or below threshold
        risk = abs(entry - sl)
        if risk <= 0:
            setup.status = "rejected"
            setup.invalidation_text = "Risk per share is zero or negative."
            return False

        reward = abs(target - entry)
        rrr = reward / risk

        # Custom Rule: if stop loss is set to 50 points, expected profit target must be at least 20–30% larger than stop loss (RRR >= 1.4)
        if abs(risk - 50.0) < 1e-2:
            if rrr < 1.4:
                setup.status = "rejected"
                setup.invalidation_text = f"Stop loss is set to 50 points, but RRR {rrr:.2f} is below the required 1.4:1 to 1.6:1 (profit target must be at least 20-30% larger than stop loss)."
                return False

        if rrr < self.min_rrr:
            setup.status = "rejected"
            setup.invalidation_text = f"RRR {rrr:.2f} is below {self.min_rrr} threshold."
            return False

        # 3. Duplicate check: prevent overlapping setup records for same asset/template within 24h
        if await self._check_duplicate_setup(setup):
            setup.status = "rejected"
            setup.invalidation_text = "Duplicate setup detected within 24-hour window."
            return False

        # 4. Liquidity check: ensure asset has sufficient volume
        if not await self._check_liquidity(setup.asset_id):
            setup.status = "rejected"
            setup.invalidation_text = f"Insufficient liquidity (20-day avg volume below {self.min_avg_volume})."
            return False

        # 5. Data Quality Check
        dq_result = await self.db.execute(
            select(DataQualityCheck)
            .where(DataQualityCheck.asset_id == setup.asset_id)
            .order_by(desc(DataQualityCheck.checked_at))
            .limit(1)
        )
        dq = dq_result.scalar_one_or_none()
        if dq and dq.status in ("failed", "stale", "incomplete"):
            setup.status = "rejected"
            setup.invalidation_text = f"Data quality is {dq.status}."
            return False

        # 6. Corporate Actions Pending Check
        ca_result = await self.db.execute(
            select(CorporateAction)
            .where(
                CorporateAction.asset_id == setup.asset_id,
                CorporateAction.applied == False
            )
            .limit(1)
        )
        if ca_result.scalar_one_or_none():
            setup.status = "rejected"
            setup.invalidation_text = "Pending corporate action detected."
            return False

        # --- Position Sizing Simulator ---
        # Account risk in absolute currency
        max_loss_amount = self.account_size * self.max_risk_pct
        
        # How many units can we buy such that (units * risk_per_share) = max_loss_amount?
        units = max_loss_amount / risk

        setup.position_size = units
        
        if setup.checklist_result is None:
            setup.checklist_result = {}
            
        new_result = dict(setup.checklist_result)
        new_result["simulated_position"] = {
            "account_size": self.account_size,
            "max_risk_pct": self.max_risk_pct,
            "max_loss_amount": max_loss_amount,
            "risk_per_share": risk,
            "units": units
        }
        setup.checklist_result = new_result
        
        # If it passed risk checks and has a valid rating, promote it
        if setup.star_rating and setup.star_rating >= 5:
            setup.status = "validated"

        return True

    async def _check_duplicate_setup(self, setup: TradingSetup) -> bool:
        """Check if an identical setup already exists in the last 24 hours."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
        result = await self.db.execute(
            select(TradingSetup.id)
            .where(
                TradingSetup.asset_id == setup.asset_id,
                TradingSetup.template_name == setup.template_name,
                TradingSetup.status != "rejected",
                TradingSetup.created_at >= cutoff,
                TradingSetup.id != (setup.id if setup.id else -1)
            )
            .limit(1)
        )
        return result.scalar_one_or_none() is not None

    async def _check_liquidity(self, asset_id: int) -> bool:
        """Ensure the asset has sufficient 20-day average volume."""
        from sqlalchemy import func
        result = await self.db.execute(
            select(func.avg(OhlcvBar.volume))
            .where(
                OhlcvBar.asset_id == asset_id,
                OhlcvBar.interval == "1d"
            )
            .order_by(desc(OhlcvBar.time))
            .limit(20)
        )
        avg_vol = result.scalar_one_or_none()
        if avg_vol is None:
            return False
        return float(avg_vol) >= self.min_avg_volume

from datetime import datetime, timezone, timedelta

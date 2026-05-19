import logging
from datetime import datetime
from decimal import Decimal
from typing import Optional, Dict, Any

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from market_ai.db.models import Asset, CorporateAction

logger = logging.getLogger("corporate_action_tracker")

class ActionSchema(BaseModel):
    internal_symbol: str
    action_type: str  # split | bonus | dividend | rights | merger | delisting
    action_date: datetime
    adjustment_factor: Optional[float] = None
    dividend_amount: Optional[float] = None
    source: Optional[str] = "api"
    details: Optional[Dict[str, Any]] = None

async def register_corporate_action(db: AsyncSession, action: ActionSchema) -> Optional[CorporateAction]:
    """
    Stores a newly detected corporate action event in the database tracking registry.
    
    Parameters:
        db: AsyncSession - Database session
        action: ActionSchema - Pydantic payload representing the action parameters
        
    Returns:
        CorporateAction - ORM instance committed to database.
    """
    try:
        # Resolve the asset to get the foreign key ID
        result = await db.execute(select(Asset).where(Asset.internal_symbol == action.internal_symbol.upper()))
        asset = result.scalar_one_or_none()
        
        if not asset:
            logger.warning(f"Corporate action skipped. Asset {action.internal_symbol} not found.")
            return None
            
        # Standardize multiplier precision to decimals safely
        adj_factor = Decimal(str(action.adjustment_factor)) if action.adjustment_factor is not None else None
        div_amt = Decimal(str(action.dividend_amount)) if action.dividend_amount is not None else None
        
        # Check for exact duplicate via ORM to gracefully prevent IntegrityErrors
        check_res = await db.execute(
            select(CorporateAction).where(
                CorporateAction.asset_id == asset.id,
                CorporateAction.action_type == action.action_type,
                CorporateAction.action_date == action.action_date
            )
        )
        existing = check_res.scalar_one_or_none()
        
        if existing:
            logger.warning(f"Corporate action skipped. Event already registered for asset {asset.id} on target date.")
            return existing

        new_action = CorporateAction(
            asset_id=asset.id,
            action_type=action.action_type,
            action_date=action.action_date,
            adjustment_factor=adj_factor,
            dividend_amount=div_amt,
            source=action.source,
            details=action.details or {},
            applied=False  # Must be explicitly backward-adjusted later
        )
        
        db.add(new_action)
        await db.commit()
        await db.refresh(new_action)
        
        date_str = action.action_date.strftime("%Y-%m-%d")
        
        if action.action_type == "split" and action.details and "ratio" in action.details:
            ratio = action.details["ratio"]
            logger.info(f"Corporate action registered. {action.internal_symbol} split {ratio} on {date_str}")
        else:
            logger.info(f"Corporate action registered. {action.internal_symbol} {action.action_type} on {date_str}")
            
        return new_action
        
    except IntegrityError as e:
        await db.rollback()
        logger.warning(f"Corporate action skipped due to integrity violation: {e}")
        return None
    except Exception as e:
        await db.rollback()
        logger.error(f"Failed to register corporate action: {e}")
        raise

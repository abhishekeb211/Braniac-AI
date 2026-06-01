"""
Backtesting router.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from market_ai.db.session import get_db
from market_ai.db.models import Asset, User, AuditLog, BacktestRun
from market_ai.security.auth import get_current_user, require_admin_user
from market_ai.data.assets.asset_resolver import resolve_to_record, AssetNotFoundError
from market_ai.features.feature_builder import FeatureBuilder
from market_ai.backtesting.walk_forward import WalkForwardBacktest
from market_ai.backtesting.comparison import compare_runs

logger = logging.getLogger(__name__)
router = APIRouter()


class BacktestRequest(BaseModel):
    symbol: str = Field(..., description="Any supported symbol")
    model_family: str = Field("lgbm", description="lgbm | catboost")
    n_splits: int = Field(3, ge=1, le=10)
    min_train_size: int = Field(200, ge=50)


@router.post("/run")
async def run_backtest(
    payload: BacktestRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user),
):
    """
    Run walk-forward backtesting for a symbol and return performance metrics.
    """
    try:
        try:
            record = resolve_to_record(payload.symbol)
        except AssetNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

        asset_result = await db.execute(
            select(Asset).where(Asset.internal_symbol == record["internal_symbol"])
        )
        asset = asset_result.scalar_one_or_none()
        if asset is None:
            raise HTTPException(status_code=404, detail=f"{record['internal_symbol']} not in DB.")

        # 1. Load features
        builder = FeatureBuilder(db)
        feature_df = await builder.load_wide(asset)
        if feature_df.empty:
            raise HTTPException(status_code=422, detail="Insufficient feature data for backtesting.")

        # 2. Setup model
        if payload.model_family == "lgbm":
            from market_ai.models.lgbm_model import LGBMModel
            model = LGBMModel(asset_type=record["asset_type"])
        elif payload.model_family == "catboost":
            from market_ai.models.catboost_model import CatBoostModel
            model = CatBoostModel(asset_type=record["asset_type"])
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported model family: {payload.model_family}")

        # 3. Run backtest (runs in thread pool as it's CPU intensive)
        import asyncio
        engine = WalkForwardBacktest(model, model_name=payload.model_family)
        
        try:
            summary = await asyncio.to_thread(
                engine.run, 
                feature_df, 
                n_splits=payload.n_splits, 
                min_train_size=payload.min_train_size
            )
        except Exception as exc:
            logger.exception("Backtest failed: %s", exc)
            raise HTTPException(status_code=500, detail=f"Backtest execution failed: {exc}")

        # 4. Format response
        response = {
            "symbol": record["internal_symbol"],
            "model": payload.model_family,
            "summary": {
                "mean_accuracy": round(summary.mean_accuracy, 4),
                "mean_f1": round(summary.mean_f1, 4),
                "mean_sharpe": round(summary.mean_sharpe, 4),
                "mean_max_drawdown": round(summary.mean_max_drawdown, 4),
                "mean_win_rate": round(summary.mean_win_rate, 4),
            },
            "splits": [
                {
                    "split_id": s.split_id,
                    "n_train": s.n_train,
                    "n_val": s.n_val,
                    "accuracy": round(s.accuracy, 4),
                    "f1": round(s.f1, 4),
                    "sharpe": round(s.sharpe, 4),
                    "mdd": round(s.max_drawdown, 4),
                    "win_rate": round(s.win_rate, 4),
                }
                for s in summary.splits
            ]
        }

        db.add(AuditLog(
            user_id=current_user.id,
            action="run_backtest",
            entity_type="backtest",
            entity_id=record["internal_symbol"],
            payload={"model": payload.model_family, "splits": payload.n_splits},
            outcome="success"
        ))
        await db.commit()
        
        return response

    except HTTPException as exc:
        raise exc
    except Exception as exc:
        logger.exception("Unhandled error in backtest route: %s", exc)
        raise HTTPException(status_code=500, detail=f"Unhandled error: {exc}")


@router.get("/compare")
async def compare_backtest_runs(
    ids: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Compare multiple saved backtest runs side-by-side.

    **ids** — comma-separated list of BacktestRun IDs, e.g. `ids=1,2,3`

    Returns a comparison table (one row per metric) and a ranked list of runs
    where rank 1 is the overall best performer.
    """
    try:
        raw_ids = [s.strip() for s in ids.split(",") if s.strip()]
        if not raw_ids:
            raise HTTPException(status_code=422, detail="At least one run id required.")
        try:
            run_ids = [int(i) for i in raw_ids]
        except ValueError:
            raise HTTPException(status_code=422, detail="ids must be integers, e.g. ids=1,2,3")
        if len(run_ids) > 10:
            raise HTTPException(status_code=422, detail="Maximum 10 runs may be compared at once.")

        result = await db.execute(
            select(BacktestRun).where(BacktestRun.id.in_(run_ids))
        )
        runs = result.scalars().all()

        missing = set(run_ids) - {r.id for r in runs}
        if missing:
            raise HTTPException(
                status_code=404,
                detail=f"BacktestRun(s) not found: {sorted(missing)}",
            )

        comparison = compare_runs(list(runs))

        return {
            "run_count": len(comparison.runs),
            "best_run_id": comparison.best_run_id,
            "ranked_runs": [
                {
                    "rank": s.rank,
                    "run_id": s.run_id,
                    "symbol": s.symbol,
                    "template": s.template_name,
                    "status": s.status,
                    "metrics": s.metrics,
                }
                for s in comparison.runs
            ],
            "comparison_table": comparison.comparison_table,
            "metric_rankings": comparison.metric_rankings,
        }

    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unhandled error in compare endpoint: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

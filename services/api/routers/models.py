"""
Models router.

POST /api/v1/models/train            Train LightGBM + CatBoost for a symbol
GET  /api/v1/models                  List model registry entries
GET  /api/v1/models/{model_name}/latest  Latest registry entry for a model
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Security
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from market_ai.db.session import get_db
from market_ai.db.models import Asset, ModelRegistry, User, AuditLog
from market_ai.security.auth import get_current_user, require_admin_user
from market_ai.data.assets.asset_resolver import resolve_to_record, AssetNotFoundError
from market_ai.features.feature_builder import FeatureBuilder

logger = logging.getLogger(__name__)
router = APIRouter()


class TrainRequest(BaseModel):
    symbol: str = Field(..., description="Any supported symbol")
    model_family: str = Field(
        "ensemble_v1",
        description="lgbm | catboost | xgboost | random_forest | ann | cnn | lstm | cnn_lstm | cnn_bilstm | tft | transformer | stacking_v2 | ensemble_v1",
    )
    n_trials: int = Field(20, ge=0, le=100, description="Optuna trials (0 = defaults)")
    n_splits: int = Field(5, ge=2, le=10)


class TrainResponse(BaseModel):
    symbol: str
    model_name: str
    accuracy: float
    f1: float
    run_id: Optional[str] = None
    artifact_uri: Optional[str] = None


@router.post("/train", response_model=TrainResponse, status_code=202)
async def train_model(
    payload: TrainRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user),
):
    """Train a model for a symbol synchronously and return metrics."""
    try:
        record = resolve_to_record(payload.symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    asset_result = await db.execute(
        select(Asset).where(Asset.internal_symbol == record["internal_symbol"])
    )
    asset = asset_result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status_code=404, detail=f"{record["internal_symbol"]} not in DB.")

    builder = FeatureBuilder(db)
    feature_df = await builder.load_wide(asset)
    if feature_df.empty:
        raise HTTPException(
            status_code=422,
            detail=f"No features found for {record["internal_symbol"]}. Run POST /features/build first.",
        )

    run_id = None
    artifact_uri = None
    accuracy = 0.0
    f1 = 0.0
    model_name = f"{payload.model_family}_{record["asset_type"]}"

    try:
        all_results = []

        if payload.model_family in ("lgbm", "ensemble_v1"):
            from market_ai.models.lgbm_model import LGBMModel
            m = LGBMModel(asset_type=record["asset_type"])
            result = m.train(feature_df, n_trials=payload.n_trials, n_splits=payload.n_splits)
            accuracy   = result.accuracy
            f1         = result.f1
            run_id     = result.run_id
            artifact_uri = result.artifact_uri
            all_results.append(result)
            db.add(ModelRegistry(
                model_name=f"lgbm_{record['asset_type']}",
                model_version="1",
                asset_type=record["asset_type"],
                mlflow_run_id=run_id,
                artifact_uri=artifact_uri,
                accuracy=accuracy,
                f1_score=f1,
                is_active=True,
            ))

        if payload.model_family in ("catboost", "ensemble_v1"):
            from market_ai.models.catboost_model import CatBoostModel
            m2 = CatBoostModel(asset_type=record["asset_type"])
            result2 = m2.train(feature_df, n_trials=payload.n_trials, n_splits=payload.n_splits)
            all_results.append(result2)
            db.add(ModelRegistry(
                model_name=f"catboost_{record['asset_type']}",
                model_version="1",
                asset_type=record["asset_type"],
                mlflow_run_id=result2.run_id,
                artifact_uri=result2.artifact_uri,
                accuracy=result2.accuracy,
                f1_score=result2.f1,
                is_active=True,
            ))

        if payload.model_family in ("xgboost", "ensemble_v1"):
            from market_ai.models.xgboost_model import XGBoostModel
            m3 = XGBoostModel(asset_type=record["asset_type"])
            result3 = m3.train(feature_df, n_trials=payload.n_trials, n_splits=payload.n_splits)
            all_results.append(result3)
            db.add(ModelRegistry(
                model_name=f"xgboost_{record['asset_type']}",
                model_version="1",
                asset_type=record["asset_type"],
                mlflow_run_id=result3.run_id,
                artifact_uri=result3.artifact_uri,
                accuracy=result3.accuracy,
                f1_score=result3.f1,
                is_active=True,
            ))

        if payload.model_family in ("random_forest", "ensemble_v1"):
            from market_ai.models.random_forest_model import RandomForestModel
            m4 = RandomForestModel(asset_type=record["asset_type"])
            result4 = m4.train(feature_df, n_trials=payload.n_trials, n_splits=payload.n_splits)
            all_results.append(result4)
            db.add(ModelRegistry(
                model_name=f"rf_{record['asset_type']}",
                model_version="1",
                asset_type=record["asset_type"],
                mlflow_run_id=result4.run_id,
                artifact_uri=result4.artifact_uri,
                accuracy=result4.accuracy,
                f1_score=result4.f1,
                is_active=True,
            ))

        # Compute ensemble metrics from all trained base models
        if payload.model_family == "ensemble_v1" and all_results:
            accuracy = sum(r.accuracy for r in all_results) / len(all_results)
            f1 = sum(r.f1 for r in all_results) / len(all_results)

    except Exception as exc:
        logger.exception("Training failed for %s: %s", record["internal_symbol"], exc)
        raise HTTPException(status_code=500, detail=f"Training failed: {exc}")

    # Persist the main entry (ensemble or single)
    if payload.model_family == "ensemble_v1":
        entry = ModelRegistry(
            model_name=model_name,
            model_version="1",
            asset_type=record["asset_type"],
            accuracy=accuracy,
            f1_score=f1,
            is_active=True,
        )
        db.add(entry)
    
    
    db.add(AuditLog(
        user_id=current_user.id,
        action="train_model",
        entity_type="model",
        entity_id=model_name,
        payload={"symbol": payload.symbol, "accuracy": accuracy},
        outcome="success"
    ))
    await db.commit()

    return TrainResponse(
        symbol=record["internal_symbol"],
        model_name=model_name,
        accuracy=round(accuracy, 4),
        f1=round(f1, 4),
        run_id=run_id,
        artifact_uri=artifact_uri,
    )


@router.get("")
async def list_models(
    asset_type: Optional[str] = Query(None, description="Filter by asset_type"),
    active_only: bool = Query(True),
    db: AsyncSession = Depends(get_db),
):
    """List model registry entries."""
    stmt = select(ModelRegistry).order_by(ModelRegistry.trained_at.desc())
    if asset_type:
        stmt = stmt.where(ModelRegistry.asset_type == asset_type)
    if active_only:
        stmt = stmt.where(ModelRegistry.is_active == True)
    result = await db.execute(stmt)
    rows = result.scalars().all()
    return [
        {
            "model_name": r.model_name,
            "model_version": r.model_version,
            "asset_type": r.asset_type,
            "accuracy": r.accuracy,
            "f1_score": r.f1_score,
            "sharpe_ratio": r.sharpe_ratio,
            "is_active": r.is_active,
            "trained_at": r.trained_at.isoformat() if r.trained_at else None,
        }
        for r in rows
    ]


@router.get("/{model_name}/latest")
async def get_model_latest(
    model_name: str,
    db: AsyncSession = Depends(get_db),
):
    """Get latest registry entry for a model name."""
    result = await db.execute(
        select(ModelRegistry)
        .where(ModelRegistry.model_name == model_name)
        .order_by(ModelRegistry.trained_at.desc())
        .limit(1)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail=f"No model found: {model_name}")
    return {
        "model_name": row.model_name,
        "model_version": row.model_version,
        "asset_type": row.asset_type,
        "mlflow_run_id": row.mlflow_run_id,
        "artifact_uri": row.artifact_uri,
        "accuracy": row.accuracy,
        "f1_score": row.f1_score,
        "sharpe_ratio": row.sharpe_ratio,
        "max_drawdown": row.max_drawdown,
        "win_rate": row.win_rate,
        "is_active": row.is_active,
        "trained_at": row.trained_at.isoformat() if row.trained_at else None,
    }


class StatusUpdateRequest(BaseModel):
    status: str = Field(..., description="draft | training | candidate | approved | production | retired | rolled_back")
    dataset_version: Optional[str] = Field("v1.0", description="Dataset and feature set version")
    comments: Optional[str] = Field(None, description="Governance comments")


@router.post("/{model_name}/status")
async def update_model_lifecycle_status(
    model_name: str,
    payload: StatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user),
):
    """
    Update model lifecycle status (e.g. draft -> training -> candidate -> approved -> production).
    Persists status changes in the audit log for full governance history.
    """
    valid_statuses = {"draft", "training", "candidate", "approved", "production", "retired", "rolled_back"}
    if payload.status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of {valid_statuses}")

    # Check if model exists
    result = await db.execute(
        select(ModelRegistry).where(ModelRegistry.model_name == model_name).limit(1)
    )
    model = result.scalar_one_or_none()
    if model is None:
        raise HTTPException(status_code=404, detail=f"Model registry entry for {model_name} not found.")

    # Update active flag depending on status
    if payload.status == "production":
        model.is_active = True
    elif payload.status in ("retired", "rolled_back"):
        model.is_active = False

    # Persist the change to Audit Log
    db.add(AuditLog(
        user_id=current_user.id,
        action="update_model_status",
        entity_type="model",
        entity_id=model_name,
        payload={
            "status": payload.status,
            "dataset_version": payload.dataset_version,
            "comments": payload.comments,
        },
        outcome="success",
    ))
    await db.commit()

    return {
        "model_name": model_name,
        "status": payload.status,
        "is_active": model.is_active,
        "dataset_version": payload.dataset_version,
        "comments": payload.comments,
    }


class PromoteRequest(BaseModel):
    is_champion: bool = Field(True, description="True for Champion, False for Challenger")
    dataset_version: Optional[str] = Field("v1.0")
    comments: Optional[str] = Field("Manual promotion to active Champion")


@router.post("/{model_name}/promote")
async def promote_model_governance(
    model_name: str,
    payload: PromoteRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user),
):
    """
    Promote model to Active Champion. Automatically demotes any other active models of the same asset type.
    """
    result = await db.execute(
        select(ModelRegistry).where(ModelRegistry.model_name == model_name).limit(1)
    )
    model = result.scalar_one_or_none()
    if model is None:
        raise HTTPException(status_code=404, detail=f"Model {model_name} not found in registry.")

    old_champions_demoted = []
    if payload.is_champion:
        # Locate other active models of the same asset type
        other_active_result = await db.execute(
            select(ModelRegistry)
            .where(ModelRegistry.asset_type == model.asset_type)
            .where(ModelRegistry.is_active == True)
            .where(ModelRegistry.id != model.id)
        )
        other_active = other_active_result.scalars().all()
        for other in other_active:
            other.is_active = False
            old_champions_demoted.append(other.model_name)
            # Log demotion/retirement
            db.add(AuditLog(
                user_id=current_user.id,
                action="demote_model",
                entity_type="model",
                entity_id=other.model_name,
                payload={"comments": f"Demoted by champion promotion of {model_name}"},
                outcome="success",
            ))

        model.is_active = True
    else:
        model.is_active = False

    # Log promotion/demotion
    db.add(AuditLog(
        user_id=current_user.id,
        action="promote_model" if payload.is_champion else "demote_model",
        entity_type="model",
        entity_id=model_name,
        payload={
            "is_champion": payload.is_champion,
            "dataset_version": payload.dataset_version,
            "comments": payload.comments,
            "demoted_models": old_champions_demoted,
        },
        outcome="success",
    ))
    await db.commit()

    return {
        "model_name": model_name,
        "is_active": model.is_active,
        "role": "champion" if model.is_active else "challenger",
        "demoted_champions": old_champions_demoted,
        "comments": payload.comments,
    }


@router.get("/{model_name}/governance")
async def get_model_governance_trail(
    model_name: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieve full lifecycle and governance audit history for the specified model.
    """
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.entity_type == "model")
        .where(AuditLog.entity_id == model_name)
        .order_by(AuditLog.created_at.desc())
    )
    logs = result.scalars().all()
    return [
        {
            "id": log.id,
            "action": log.action,
            "payload": log.payload,
            "outcome": log.outcome,
            "timestamp": log.created_at.isoformat(),
        }
        for log in logs
    ]

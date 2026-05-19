"""
Automated model retraining tasks.
"""

from __future__ import annotations

import logging
from typing import Literal

from services.worker.celery_app import app
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import Asset, ModelRegistry
from market_ai.features.feature_builder import FeatureBuilder
from sqlalchemy import select

logger = logging.getLogger(__name__)

AssetType = Literal["equity_us", "equity_india", "crypto", "index", "forex", "commodity"]

@app.task(name="services.worker.tasks.training.retrain_all_models")
async def retrain_all_models(n_trials: int = 20, n_splits: int = 5):
    """
    Trigger retraining for all supported asset types.
    """
    asset_types: list[AssetType] = ["equity_us", "equity_india", "crypto"]

    results = []
    for atype in asset_types:
        try:
            logger.info("Starting automated retraining for asset_type: %s", atype)
            res = await retrain_model_for_type.delay(atype, n_trials, n_splits)
            results.append(res.id)
        except Exception as exc:
            logger.error("Failed to trigger retraining for %s: %s", atype, exc)

    return {"status": "triggered", "job_ids": results}


@app.task(name="services.worker.tasks.training.retrain_model_for_type")
async def retrain_model_for_type(asset_type: str, n_trials: int = 20, n_splits: int = 5):
    """
    Retrain all model families for a specific asset type using a representative symbol.
    """
    async with AsyncSessionLocal() as db:
        # 1. Find a representative symbol for this asset type with the most data
        stmt = (
            select(Asset)
            .where(Asset.asset_type == asset_type, Asset.active == True)
            .limit(1)
        )
        result = await db.execute(stmt)
        asset = result.scalar_one_or_none()

        if not asset:
            logger.warning("No active assets found for type %s. Skipping training.", asset_type)
            return {"status": "skipped", "reason": "no_assets"}

        # 2. Build features
        builder = FeatureBuilder(db)
        feature_df = await builder.load_wide(asset)
        if feature_df.empty:
            logger.warning("No features found for %s (%s). Skipping.", asset.internal_symbol, asset_type)
            return {"status": "skipped", "reason": "no_features"}

        all_results = {}

        # 3. Train LightGBM
        from market_ai.models.lgbm_model import LGBMModel
        lgbm = LGBMModel(asset_type=asset_type)
        lgbm_res = lgbm.train(feature_df, n_trials=n_trials, n_splits=n_splits)
        all_results["lgbm"] = lgbm_res
        db.add(ModelRegistry(
            model_name=f"lgbm_{asset_type}", model_version="1", asset_type=asset_type,
            mlflow_run_id=lgbm_res.run_id, artifact_uri=lgbm_res.artifact_uri,
            accuracy=lgbm_res.accuracy, f1_score=lgbm_res.f1, is_active=True,
        ))

        # 4. Train CatBoost
        from market_ai.models.catboost_model import CatBoostModel
        cat = CatBoostModel(asset_type=asset_type)
        cat_res = cat.train(feature_df, n_trials=n_trials, n_splits=n_splits)
        all_results["catboost"] = cat_res
        db.add(ModelRegistry(
            model_name=f"catboost_{asset_type}", model_version="1", asset_type=asset_type,
            mlflow_run_id=cat_res.run_id, artifact_uri=cat_res.artifact_uri,
            accuracy=cat_res.accuracy, f1_score=cat_res.f1, is_active=True,
        ))

        # 5. Train XGBoost
        try:
            from market_ai.models.xgboost_model import XGBoostModel
            xgb_model = XGBoostModel(asset_type=asset_type)
            xgb_res = xgb_model.train(feature_df, n_trials=n_trials, n_splits=n_splits)
            all_results["xgboost"] = xgb_res
            db.add(ModelRegistry(
                model_name=f"xgboost_{asset_type}", model_version="1", asset_type=asset_type,
                mlflow_run_id=xgb_res.run_id, artifact_uri=xgb_res.artifact_uri,
                accuracy=xgb_res.accuracy, f1_score=xgb_res.f1, is_active=True,
            ))
        except ImportError:
            logger.warning("xgboost not installed — skipping XGBoost training for %s", asset_type)

        # 6. Train Random Forest
        from market_ai.models.random_forest_model import RandomForestModel
        rf = RandomForestModel(asset_type=asset_type)
        rf_res = rf.train(feature_df, n_trials=n_trials, n_splits=n_splits)
        all_results["random_forest"] = rf_res
        db.add(ModelRegistry(
            model_name=f"rf_{asset_type}", model_version="1", asset_type=asset_type,
            mlflow_run_id=rf_res.run_id, artifact_uri=rf_res.artifact_uri,
            accuracy=rf_res.accuracy, f1_score=rf_res.f1, is_active=True,
        ))

        # 7. Register ensemble (average of all base models)
        accuracies = [r.accuracy for r in all_results.values()]
        f1s = [r.f1 for r in all_results.values()]
        ensemble_acc = sum(accuracies) / len(accuracies)
        ensemble_f1 = sum(f1s) / len(f1s)
        db.add(ModelRegistry(
            model_name=f"ensemble_v1_{asset_type}", model_version="1", asset_type=asset_type,
            accuracy=ensemble_acc, f1_score=ensemble_f1, is_active=True,
        ))

        await db.commit()
        logger.info("Successfully retrained %d models for %s", len(all_results), asset_type)

        return {
            "status": "success",
            "asset_type": asset_type,
            "models_trained": list(all_results.keys()),
            "ensemble_accuracy": round(ensemble_acc, 4),
            "ensemble_f1": round(ensemble_f1, 4),
        }

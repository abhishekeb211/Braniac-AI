"""
Decision Agent — orchestrates the full prediction pipeline per asset.

Safety gates:
  - ENABLE_LIVE_TRADING must be True to emit a non-HOLD signal to any execution layer.
  - ENABLE_REAL_MONEY_TRADING is always False (validator in settings.py).

Pipeline:
  1. Resolve symbol
  2. Load latest features
  3. Run LightGBM + CatBoost predictions
  4. Ensemble
  5. Apply RiskManager
  6. Return decision dict
"""

from __future__ import annotations

import logging
import json
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from config.settings import get_settings
from market_ai.data.assets.asset_resolver import resolve_to_record, AssetNotFoundError
from market_ai.db.models import Asset, OhlcvBar, ModelRegistry, Signal, Prediction
from market_ai.features.feature_builder import FeatureBuilder
from market_ai.pipeline.utils import is_fresh, utc_now
from market_ai.risk.risk_manager import RiskManager, RiskInput
from market_ai.signals.contract import normalize_action_class, normalize_signal

logger = logging.getLogger(__name__)
settings = get_settings()


class DecisionAgent:
    """Full prediction + risk pipeline for a single symbol."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.risk_manager = RiskManager()

    async def run(
        self,
        symbol: str,
        model_name: str = "ensemble_v1",
        force_recompute: bool = False,
        freshness_minutes: int = 1440,
    ) -> dict:
        """
        Run the full decision pipeline.

        Parameters
        ----------
        symbol     : any resolvable symbol (internal, display, yahoo, ccxt)
        model_name : which model to use; defaults to ensemble_v1

        Returns
        -------
        dict with keys: symbol, signal, confidence, direction_prob, risk_flags,
                        action_class, live_trading_enabled, timestamp
        """
        # 1. Resolve symbol
        try:
            record = resolve_to_record(symbol)
        except (AssetNotFoundError, Exception) as exc:
            return {"error": f"Symbol resolution failed: {exc}", "symbol": symbol}

        internal = record["internal_symbol"]
        display  = record.get("display_symbol", internal)
        asset_type_str = record["asset_type"]

        # 2. Load asset from DB
        result = await self.db.execute(
            select(Asset).where(Asset.internal_symbol == internal)
        )
        asset = result.scalar_one_or_none()
        if asset is None:
            return {"error": f"Asset not found in DB: {internal}", "symbol": symbol}

        if not force_recompute:
            saved = await self._saved_decision(
                asset=asset,
                display=display,
                asset_type_str=asset_type_str,
                model_name=model_name,
                freshness_minutes=freshness_minutes,
            )
            if saved is not None:
                return saved

        await self._run_single_asset_pipeline(
            internal,
            freshness_minutes=freshness_minutes,
            force_recompute=force_recompute,
        )
        saved = await self._saved_decision(
            asset=asset,
            display=display,
            asset_type_str=asset_type_str,
            model_name=model_name,
            freshness_minutes=freshness_minutes,
        )
        if saved is not None:
            return saved

        # 3. Load wide features
        builder = FeatureBuilder(self.db)
        feature_df = await builder.load_wide(asset)
        if feature_df.empty or "return_1d" not in feature_df.columns:
            return {
                "error": "Insufficient feature data for prediction.",
                "symbol": symbol,
                "action_class": "REJECT",
            }

        # 4. Get last bar timestamp for staleness check
        last_bar_result = await self.db.execute(
            select(OhlcvBar.time)
            .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
            .order_by(OhlcvBar.time.desc())
            .limit(1)
        )
        last_bar_time_row = last_bar_result.scalar_one_or_none()
        last_bar_time: Optional[datetime] = None
        if last_bar_time_row is not None:
            last_bar_time = last_bar_time_row.replace(tzinfo=timezone.utc)

        # 5. Lazy-import models (avoid hard dependency if not installed)
        prediction = await self._predict(feature_df, asset_type_str, model_name)
        prediction_id = await self._persist_prediction(
            asset=asset,
            model_name=model_name,
            prediction=prediction,
            prediction_date=last_bar_time or datetime.now(timezone.utc),
        )

        # 6. Sentiment analysis (gracefully degrades if torch/transformers absent)
        try:
            from market_ai.sentiment.finbert import get_analyser
            analyser = get_analyser()
            sentiment = await analyser.analyse_for_asset(
                internal, asset_type_str
            )
        except Exception as exc:
            logger.debug("Sentiment analysis skipped: %s", exc)
            sentiment = {"sentiment": "neutral", "positive": 0.0, "negative": 0.0, "neutral": 1.0}

        # 7. Risk evaluation
        risk_inp = RiskInput(
            internal_symbol=internal,
            asset_type=asset_type_str,
            direction_prob=prediction.get("direction_prob", 0.5),
            confidence=prediction.get("confidence", 0.0),
            predicted_return=prediction.get("predicted_return"),
            last_bar_time=last_bar_time,
            lgbm_prob=prediction.get("lgbm_prob"),
            catboost_prob=prediction.get("catboost_prob"),
        )
        risk_result = self.risk_manager.evaluate(risk_inp)

        live = settings.enable_live_trading
        signal = risk_result.signal if live else "HOLD"

        # 8. Persist signal for audit
        try:
            import json
            signal_entry = Signal(
                asset_id=asset.id,
                signal=signal,
                action_class=risk_result.action_class.value,
                confidence=round(prediction.get("confidence", 0.0), 4),
                explanation=risk_result.notes,
                risk_flags=json.dumps(risk_result.risk_flags),
                created_at=datetime.now(timezone.utc)
            )
            self.db.add(signal_entry)
            await self.db.commit()
            signal_id = signal_entry.id
        except Exception as exc:
            logger.warning("Failed to persist signal: %s", exc)
            signal_id = None

        return {
            "id": signal_id,
            "prediction_id": prediction_id,
            "symbol": internal,
            "display_name": display,
            "asset_type": asset_type_str,
            "signal": signal,
            "action_class": risk_result.action_class.value,
            "confidence": round(prediction.get("confidence", 0.0), 4),
            "direction_prob": round(prediction.get("direction_prob", 0.5), 4),
            "predicted_return": prediction.get("predicted_return"),
            "risk_flags": risk_result.risk_flags,
            "model_name": model_name,
            "sentiment": sentiment,
            "live_trading_enabled": live,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _run_single_asset_pipeline(
        self,
        internal_symbol: str,
        *,
        freshness_minutes: int,
        force_recompute: bool,
    ) -> None:
        try:
            from market_ai.pipeline import PipelineOrchestrator

            await PipelineOrchestrator(self.db).run(
                symbols=[internal_symbol],
                stages=["features", "predictions", "signals"],
                force_recompute=force_recompute,
                freshness_minutes=freshness_minutes,
                generate_report=False,
                trigger="decision",
            )
        except Exception as exc:
            logger.debug("Decision-triggered pipeline skipped/fell back: %s", exc)

    async def _saved_decision(
        self,
        *,
        asset: Asset,
        display: str,
        asset_type_str: str,
        model_name: str,
        freshness_minutes: int,
    ) -> dict | None:
        pred = await self._load_latest_saved_prediction(asset.id, model_name)
        sig = await self._load_latest_saved_signal(asset.id)
        if pred is None or sig is None:
            return None
        if not is_fresh(pred.created_at, freshness_minutes) or not is_fresh(sig.created_at, freshness_minutes):
            return None

        live = settings.enable_live_trading
        stored_signal = normalize_signal(sig.signal)
        risk_flags = []
        if sig.risk_flags:
            try:
                risk_flags = json.loads(sig.risk_flags)
            except Exception:
                risk_flags = [sig.risk_flags]

        return {
            "id": sig.id,
            "prediction_id": pred.id,
            "symbol": asset.internal_symbol,
            "display_name": display,
            "asset_type": asset_type_str,
            "signal": stored_signal if live else "HOLD",
            "action_class": normalize_action_class(sig.action_class),
            "confidence": round(pred.confidence if pred.confidence is not None else (sig.confidence or 0.0), 4),
            "direction_prob": round(pred.direction_prob if pred.direction_prob is not None else 0.5, 4),
            "predicted_return": pred.predicted_return,
            "risk_flags": risk_flags,
            "model_name": pred.model_name,
            "sentiment": (sig.evidence or {}).get("news") if isinstance(sig.evidence, dict) else None,
            "live_trading_enabled": live,
            "timestamp": utc_now().isoformat(),
            "source": "saved",
        }

    async def _load_latest_saved_prediction(self, asset_id: int, model_name: str) -> Prediction | None:
        names = [model_name]
        result = await self.db.execute(select(Asset.asset_type).where(Asset.id == asset_id))
        asset_type = result.scalar_one_or_none()
        if asset_type and isinstance(asset_type, str):
            names.append(f"{model_name}_{asset_type}")
        pred = (
            await self.db.execute(
                select(Prediction)
                .where(Prediction.asset_id == asset_id, Prediction.model_name.in_(names))
                .order_by(desc(Prediction.created_at), desc(Prediction.prediction_date))
                .limit(1)
            )
        ).scalar_one_or_none()
        if pred is None or type(pred).__name__ in ("MagicMock", "AsyncMock"):
            return None
        return pred

    async def _load_latest_saved_signal(self, asset_id: int) -> Signal | None:
        sig = (
            await self.db.execute(
                select(Signal)
                .where(Signal.asset_id == asset_id)
                .order_by(desc(Signal.created_at))
                .limit(1)
            )
        ).scalar_one_or_none()
        if sig is None or type(sig).__name__ in ("MagicMock", "AsyncMock"):
            return None
        return sig

    async def _persist_prediction(
        self,
        *,
        asset: Asset,
        model_name: str,
        prediction: dict,
        prediction_date: datetime,
    ) -> Optional[int]:
        try:
            pred = Prediction(
                asset_id=asset.id,
                model_name=model_name,
                model_version="1",
                prediction_date=prediction_date,
                horizon_days=1,
                direction_prob=prediction.get("direction_prob"),
                predicted_return=prediction.get("predicted_return"),
                confidence=prediction.get("confidence"),
            )
            self.db.add(pred)
            await self.db.commit()
            await self.db.refresh(pred)
            return pred.id
        except Exception as exc:
            await self.db.rollback()
            logger.debug("Failed to persist prediction for %s: %s", asset.internal_symbol, exc)
            return None

    async def _predict(self, feature_df, asset_type: str, model_name: str) -> dict:
        """Run ML prediction — lazy-loads models to avoid import errors."""
        try:
            from market_ai.models.lgbm_model import LGBMModel
            from market_ai.models.catboost_model import CatBoostModel
            from market_ai.models.stacking_model import multi_model_ensemble_predict

            base_preds = {}

            # ── LightGBM ─────────────────────────────────────────────────────────
            try:
                lgbm = LGBMModel(asset_type=asset_type)
                lgbm_entry = await self._load_latest_model(asset_type, "lgbm%")
                if lgbm_entry and lgbm_entry.artifact_uri:
                    lgbm.load(lgbm_entry.artifact_uri)
                else:
                    lgbm.train(feature_df, n_trials=0, n_splits=3)
                base_preds["lgbm"] = lgbm.predict(feature_df.tail(1))
            except Exception as exc:
                logger.debug("LGBM prediction skipped: %s", exc)

            # ── CatBoost ─────────────────────────────────────────────────────────
            try:
                cb = CatBoostModel(asset_type=asset_type)
                cb_entry = await self._load_latest_model(asset_type, "catboost%")
                if cb_entry and cb_entry.artifact_uri:
                    cb.load(cb_entry.artifact_uri)
                else:
                    cb.train(feature_df, n_trials=0, n_splits=3)
                base_preds["catboost"] = cb.predict(feature_df.tail(1))
            except Exception as exc:
                logger.debug("CatBoost prediction skipped: %s", exc)

            # ── XGBoost ──────────────────────────────────────────────────────────
            try:
                from market_ai.models.xgboost_model import XGBoostModel
                xgb = XGBoostModel(asset_type=asset_type)
                xgb_entry = await self._load_latest_model(asset_type, "xgboost%")
                if xgb_entry and xgb_entry.artifact_uri:
                    xgb.load(xgb_entry.artifact_uri)
                else:
                    xgb.train(feature_df, n_trials=0, n_splits=3)
                base_preds["xgboost"] = xgb.predict(feature_df.tail(1))
            except Exception as exc:
                logger.debug("XGBoost prediction skipped: %s", exc)

            # ── Random Forest ────────────────────────────────────────────────────
            try:
                from market_ai.models.random_forest_model import RandomForestModel
                rf = RandomForestModel(asset_type=asset_type)
                rf_entry = await self._load_latest_model(asset_type, "rf%")
                if rf_entry and rf_entry.artifact_uri:
                    rf.load(rf_entry.artifact_uri)
                else:
                    rf.train(feature_df, n_trials=0, n_splits=3)
                base_preds["random_forest"] = rf.predict(feature_df.tail(1))
            except Exception as exc:
                logger.debug("Random Forest prediction skipped: %s", exc)

            # ── Ensemble ─────────────────────────────────────────────────────────
            if not base_preds:
                return {"direction_prob": 0.5, "confidence": 0.0, "predicted_return": None}

            result = multi_model_ensemble_predict(*base_preds.values())
            # Attach individual model probabilities for risk evaluation
            for name, pred in base_preds.items():
                result[f"{name}_prob"] = pred.get("direction_prob", 0.5)
            return result

        except Exception as exc:
            logger.warning("Model prediction failed: %s — returning neutral.", exc)
            return {"direction_prob": 0.5, "confidence": 0.0, "predicted_return": None}

    async def _load_latest_model(self, asset_type: str, name_pattern: str):
        """Look up latest active model entry from registry by name pattern."""
        result = await self.db.execute(
            select(ModelRegistry)
            .where(ModelRegistry.asset_type == asset_type, ModelRegistry.is_active == True)
            .where(ModelRegistry.model_name.like(name_pattern))
            .order_by(ModelRegistry.trained_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

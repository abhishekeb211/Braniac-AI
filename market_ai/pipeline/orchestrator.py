from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any

import pandas as pd
from sqlalchemy import desc, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import get_settings
from market_ai.data.assets.asset_resolver import AssetNotFoundError, resolve_to_record
from market_ai.data.compliance import enforce_data_compliance
from market_ai.data.quality.ohlcv_validator import validate_ohlcv
from market_ai.db.models import (
    Asset,
    DataQualityCheck,
    DataSourceAudit,
    Feature,
    OhlcvBar,
    PipelineAssetResult,
    PipelineRun,
    Prediction,
    Signal,
    TradingSetup,
)
from market_ai.features.feature_builder import FeatureBuilder
from market_ai.pipeline.utils import as_signal_as_of, build_input_hash, ensure_utc, is_fresh, utc_now

logger = logging.getLogger(__name__)


DEFAULT_STAGES = (
    "ingestion",
    "features",
    "setups",
    "backtests",
    "predictions",
    "signals",
    "paper_readiness",
)
KNOWN_STAGES = set(DEFAULT_STAGES) | {"reports"}


@dataclass
class StageOutcome:
    stage: str
    status: str
    input_hash: str | None = None
    output_ids: dict[str, Any] = field(default_factory=dict)
    rows_inserted: int = 0
    rows_reused: int = 0
    rows_skipped: int = 0
    freshness_state: str | None = None
    error_message: str | None = None


class PipelineOrchestrator:
    """Run the StockAI research pipeline once and save reusable outputs."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.settings = get_settings()

    async def run(
        self,
        *,
        run_id: str | None = None,
        symbols: list[str] | None = None,
        stages: list[str] | None = None,
        force_recompute: bool = False,
        freshness_minutes: int = 1440,
        include_intraday: bool = False,
        generate_report: bool = True,
        trigger: str = "api",
    ) -> dict[str, Any]:
        run_id = run_id or str(uuid.uuid4())
        selected_stages = self._normalize_stages(stages)
        assets = await self._load_assets(symbols)
        started_at = utc_now()

        run = PipelineRun(
            id=run_id,
            trigger=trigger,
            status="running",
            requested_symbols=symbols or [],
            requested_stages=selected_stages,
            force_recompute=force_recompute,
            freshness_minutes=freshness_minutes,
            include_intraday=include_intraday,
            generate_report=generate_report,
            total_assets=len(assets),
            processed_assets=0,
            started_at=started_at,
            run_metadata={"model_name": "ensemble_v1"},
        )
        self.db.add(run)
        await self.db.commit()
        await self._publish_progress(run, current_symbol="")

        global_setup_rows = 0
        if "setups" in selected_stages and force_recompute:
            global_setup_rows = await self._run_global_setup_scan()

        for index, asset in enumerate(assets, start=1):
            for stage in selected_stages:
                if stage == "reports":
                    continue
                started_stage = utc_now()
                try:
                    outcome = await self._run_asset_stage(
                        asset,
                        stage,
                        run_id=run_id,
                        force_recompute=force_recompute,
                        freshness_minutes=freshness_minutes,
                        include_intraday=include_intraday,
                        global_setup_rows=global_setup_rows,
                    )
                except Exception as exc:
                    logger.exception("Pipeline stage failed: %s %s", asset.internal_symbol, stage)
                    outcome = StageOutcome(stage=stage, status="failed", error_message=str(exc))

                await self._record_asset_result(run_id, asset, outcome, started_stage)
                self._apply_outcome_totals(run, outcome)

            run.processed_assets = index
            run.progress_pct = round((index / max(len(assets), 1)) * 100, 2)
            await self.db.commit()
            await self._publish_progress(run, current_symbol=asset.internal_symbol)

        if generate_report or "reports" in selected_stages:
            outcome = await self._run_report_stage(run_id)
            await self._record_asset_result(run_id, None, outcome, utc_now())
            self._apply_outcome_totals(run, outcome)

        run.status = "failed" if run.failure_count else "success"
        run.completed_at = utc_now()
        run.progress_pct = 100.0
        await self.db.commit()
        await self._publish_progress(run, current_symbol="")
        return self._run_to_dict(run)

    def _normalize_stages(self, stages: list[str] | None) -> list[str]:
        selected = stages or list(DEFAULT_STAGES)
        normalized = []
        for stage in selected:
            clean = stage.strip().lower()
            if clean in KNOWN_STAGES and clean not in normalized:
                normalized.append(clean)
        return normalized or list(DEFAULT_STAGES)

    async def _load_assets(self, symbols: list[str] | None) -> list[Asset]:
        if not symbols:
            result = await self.db.execute(select(Asset).where(Asset.active == True).order_by(Asset.internal_symbol))
            return list(result.scalars().all())

        internal_symbols: list[str] = []
        for symbol in symbols:
            try:
                record = resolve_to_record(symbol)
                internal_symbols.append(record["internal_symbol"])
            except AssetNotFoundError:
                internal_symbols.append(symbol)

        result = await self.db.execute(
            select(Asset).where(Asset.internal_symbol.in_(internal_symbols), Asset.active == True).order_by(Asset.internal_symbol)
        )
        return list(result.scalars().all())

    async def _run_asset_stage(
        self,
        asset: Asset,
        stage: str,
        *,
        run_id: str,
        force_recompute: bool,
        freshness_minutes: int,
        include_intraday: bool,
        global_setup_rows: int,
    ) -> StageOutcome:
        if stage == "ingestion":
            return await self._run_ingestion_stage(asset, force_recompute=force_recompute, include_intraday=include_intraday)
        if stage == "features":
            return await self._run_features_stage(asset, force_recompute=force_recompute)
        if stage == "setups":
            return await self._run_setups_stage(asset, global_setup_rows=global_setup_rows)
        if stage == "backtests":
            return await self._run_backtests_stage(asset)
        if stage == "predictions":
            return await self._run_prediction_stage(asset, run_id=run_id, force_recompute=force_recompute, freshness_minutes=freshness_minutes)
        if stage == "signals":
            return await self._run_signal_stage(asset, run_id=run_id, force_recompute=force_recompute, freshness_minutes=freshness_minutes)
        if stage == "paper_readiness":
            return await self._run_paper_readiness_stage(asset)
        return StageOutcome(stage=stage, status="skipped", rows_skipped=1, freshness_state="unknown_stage")

    async def _latest_bar(self, asset_id: int) -> OhlcvBar | None:
        return (
            await self.db.execute(
                select(OhlcvBar)
                .where(OhlcvBar.asset_id == asset_id, OhlcvBar.interval == "1d")
                .order_by(desc(OhlcvBar.time))
                .limit(1)
            )
        ).scalar_one_or_none()

    async def _run_ingestion_stage(self, asset: Asset, *, force_recompute: bool, include_intraday: bool) -> StageOutcome:
        latest = await self._latest_bar(asset.id)
        if latest is not None and not force_recompute:
            return StageOutcome(
                stage="ingestion",
                status="reused",
                output_ids={"latest_bar_time": latest.time.isoformat()},
                rows_reused=1,
                freshness_state="existing_bars",
            )

        try:
            record = resolve_to_record(asset.internal_symbol)
        except AssetNotFoundError as exc:
            return StageOutcome(stage="ingestion", status="failed", rows_skipped=1, error_message=str(exc))

        interval = "1d"
        enforce_data_compliance(interval=interval, endpoint_type="pipeline")
        from market_ai.data.sources import source_router

        end = date.today()
        start = source_router.default_history_start(record, interval, end)
        fetch_result = source_router.fetch_ohlcv_with_metadata(record, start, end, interval)
        df = fetch_result.dataframe
        if df.empty:
            audit = DataSourceAudit(
                asset_id=asset.id,
                source=fetch_result.source,
                provider_symbol=record.get("yahoo_symbol") or record.get("ccxt_symbol") or asset.internal_symbol,
                data_type="ohlcv",
                start_time=start,
                end_time=end,
                rows_fetched=0,
                rows_inserted=0,
                rows_skipped=1,
                status="error",
                ingestion_status="failed",
                error_message="No bars returned from source router.",
            )
            self.db.add(audit)
            await self.db.commit()
            return StageOutcome(stage="ingestion", status="failed", rows_skipped=1, error_message=audit.error_message)

        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        df = df.sort_index()

        rows = [
            {
                "asset_id": asset.id,
                "time": idx.to_pydatetime(),
                "interval": interval,
                "open": float(row["open"]) if pd.notna(row.get("open")) else None,
                "high": float(row["high"]) if pd.notna(row.get("high")) else None,
                "low": float(row["low"]) if pd.notna(row.get("low")) else None,
                "close": float(row["close"]) if pd.notna(row.get("close")) else None,
                "volume": float(row["volume"]) if pd.notna(row.get("volume")) else None,
                "source": fetch_result.source,
            }
            for idx, row in df.iterrows()
        ]
        stmt = pg_insert(OhlcvBar.__table__).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=["asset_id", "time", "interval"])
        result = await self.db.execute(stmt)
        rows_inserted = result.rowcount if result.rowcount is not None and result.rowcount >= 0 else len(rows)

        exchange = record.get("exchange") or ("CRYPTO" if record.get("asset_type") == "crypto" else "NYSE")
        quality = validate_ohlcv(df, exchange=exchange, has_unapplied_ca=False, interval=interval)
        quality_dict = quality.to_dict()
        self.db.add(
            DataSourceAudit(
                asset_id=asset.id,
                source=fetch_result.source,
                provider_symbol=record.get("yahoo_symbol") or record.get("ccxt_symbol") or asset.internal_symbol,
                data_type="ohlcv",
                start_time=start,
                end_time=end,
                rows_fetched=len(df),
                rows_inserted=rows_inserted,
                rows_skipped=max(len(rows) - rows_inserted, 0),
                status="success",
                ingestion_status="success",
            )
        )
        self.db.add(
            DataQualityCheck(
                asset_id=asset.id,
                check_date=datetime.combine(end, datetime.min.time(), tzinfo=timezone.utc),
                exchange=exchange,
                status=quality.status,
                issues=quality_dict["issues"],
            )
        )
        await self.db.commit()
        return StageOutcome(
            stage="ingestion",
            status="success",
            rows_inserted=rows_inserted,
            rows_reused=max(len(rows) - rows_inserted, 0),
            output_ids={"source": fetch_result.source, "quality_status": quality.status},
            freshness_state="refreshed",
        )

    async def _run_features_stage(self, asset: Asset, *, force_recompute: bool) -> StageOutcome:
        latest_bar = await self._latest_bar(asset.id)
        if latest_bar is None:
            return StageOutcome(stage="features", status="skipped", rows_skipped=1, freshness_state="missing_bars")

        latest_feature_date = (
            await self.db.execute(select(func.max(Feature.feature_date)).where(Feature.asset_id == asset.id))
        ).scalar()
        input_hash = build_input_hash(
            {"stage": "features", "asset_id": asset.id, "bar_time": latest_bar.time, "bar_close": latest_bar.close}
        )
        if latest_feature_date and ensure_utc(latest_feature_date) >= ensure_utc(latest_bar.time) and not force_recompute:
            return StageOutcome(
                stage="features",
                status="reused",
                input_hash=input_hash,
                output_ids={"feature_date": latest_feature_date.isoformat()},
                rows_reused=1,
                freshness_state="current",
            )

        rows = await FeatureBuilder(self.db).build_and_store(asset, overwrite=False)
        return StageOutcome(
            stage="features",
            status="success" if rows else "skipped",
            input_hash=input_hash,
            rows_inserted=rows,
            rows_skipped=0 if rows else 1,
            freshness_state="refreshed" if rows else "no_features",
        )

    async def _run_global_setup_scan(self) -> int:
        from market_ai.strategies.setup_engine import SetupEngine

        try:
            return await SetupEngine(self.db).scan_and_generate_setups()
        except Exception as exc:
            logger.warning("Global setup scan failed: %s", exc)
            return 0

    async def _run_setups_stage(self, asset: Asset, *, global_setup_rows: int) -> StageOutcome:
        count = (
            await self.db.execute(
                select(func.count(TradingSetup.id)).where(
                    TradingSetup.asset_id == asset.id,
                    TradingSetup.status.in_(["validated", "watchlist_only"]),
                )
            )
        ).scalar() or 0
        return StageOutcome(
            stage="setups",
            status="success" if global_setup_rows else "reused",
            output_ids={"active_setups": int(count)},
            rows_inserted=global_setup_rows,
            rows_reused=int(count),
            freshness_state="scan_once" if global_setup_rows else "existing_setups",
        )

    async def _run_backtests_stage(self, asset: Asset) -> StageOutcome:
        from market_ai.db.models import BacktestRun

        count = (
            await self.db.execute(select(func.count(BacktestRun.id)).where(BacktestRun.symbol.in_([asset.internal_symbol, f"ASSET_{asset.id}"])))
        ).scalar() or 0
        return StageOutcome(
            stage="backtests",
            status="reused" if count else "skipped",
            output_ids={"completed_backtests": int(count)},
            rows_reused=int(count),
            rows_skipped=0 if count else 1,
            freshness_state="existing_backtests" if count else "no_backtest_window",
        )

    async def _feature_frame_and_hash(self, asset: Asset, model_name: str) -> tuple[Any, str, datetime | None]:
        feature_df = await FeatureBuilder(self.db).load_wide(asset)
        latest_feature_time = None
        if not feature_df.empty:
            latest_feature_time = feature_df.index[-1].to_pydatetime()
        latest_bar = await self._latest_bar(asset.id)
        payload = {
            "stage": "prediction",
            "asset_id": asset.id,
            "model_name": model_name,
            "latest_feature_time": latest_feature_time,
            "latest_bar_time": latest_bar.time if latest_bar else None,
            "latest_feature_values": feature_df.tail(1).to_dict("records")[0] if not feature_df.empty else {},
        }
        return feature_df, build_input_hash(payload), latest_bar.time if latest_bar else latest_feature_time

    async def _run_prediction_stage(
        self,
        asset: Asset,
        *,
        run_id: str,
        force_recompute: bool,
        freshness_minutes: int,
    ) -> StageOutcome:
        model_name = "ensemble_v1"
        feature_df, input_hash, as_of = await self._feature_frame_and_hash(asset, model_name)
        if feature_df.empty or "return_1d" not in feature_df.columns:
            return StageOutcome(stage="predictions", status="skipped", input_hash=input_hash, rows_skipped=1, freshness_state="missing_features")

        existing = await self._latest_prediction(asset.id, model_name, input_hash)
        if existing and not force_recompute and is_fresh(existing.created_at, freshness_minutes):
            return StageOutcome(
                stage="predictions",
                status="reused",
                input_hash=input_hash,
                output_ids={"prediction_id": existing.id},
                rows_reused=1,
                freshness_state="fresh",
            )

        from market_ai.agents.decision_agent import DecisionAgent

        prediction = await DecisionAgent(self.db)._predict(feature_df, asset.asset_type, model_name)
        prediction_date = as_signal_as_of(as_of)
        pred = Prediction(
            asset_id=asset.id,
            model_name=model_name,
            model_version="1",
            run_id=None,
            split_id=None,
            prediction_date=prediction_date,
            horizon_days=1,
            direction_prob=prediction.get("direction_prob"),
            predicted_return=prediction.get("predicted_return"),
            confidence=prediction.get("confidence"),
            input_hash=input_hash,
            pipeline_run_id=run_id,
        )
        self.db.add(pred)
        try:
            await self.db.commit()
            await self.db.refresh(pred)
        except Exception:
            await self.db.rollback()
            existing = await self._latest_prediction(asset.id, model_name, input_hash)
            if existing:
                return StageOutcome(
                    stage="predictions",
                    status="reused",
                    input_hash=input_hash,
                    output_ids={"prediction_id": existing.id},
                    rows_reused=1,
                    freshness_state="race_reused",
                )
            raise

        return StageOutcome(
            stage="predictions",
            status="success",
            input_hash=input_hash,
            output_ids={"prediction_id": pred.id},
            rows_inserted=1,
            freshness_state="created",
        )

    async def _latest_prediction(self, asset_id: int, model_name: str, input_hash: str | None = None) -> Prediction | None:
        stmt = select(Prediction).where(Prediction.asset_id == asset_id, Prediction.model_name == model_name)
        if input_hash:
            stmt = stmt.where(Prediction.input_hash == input_hash)
        stmt = stmt.order_by(desc(Prediction.created_at), desc(Prediction.prediction_date)).limit(1)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def _run_signal_stage(
        self,
        asset: Asset,
        *,
        run_id: str,
        force_recompute: bool,
        freshness_minutes: int,
    ) -> StageOutcome:
        latest_prediction = await self._latest_prediction(asset.id, "ensemble_v1")
        latest_setup_id = (
            await self.db.execute(
                select(TradingSetup.id)
                .where(TradingSetup.asset_id == asset.id, TradingSetup.status.in_(["validated", "watchlist_only"]))
                .order_by(desc(TradingSetup.created_at))
                .limit(1)
            )
        ).scalar()
        latest_dq = (
            await self.db.execute(
                select(DataQualityCheck.id, DataQualityCheck.status)
                .where(DataQualityCheck.asset_id == asset.id)
                .order_by(desc(DataQualityCheck.checked_at))
                .limit(1)
            )
        ).first()
        latest_bar = await self._latest_bar(asset.id)
        signal_as_of = as_signal_as_of(latest_bar.time if latest_bar else utc_now())
        input_hash = build_input_hash(
            {
                "stage": "signal",
                "asset_id": asset.id,
                "timeframe": "1d",
                "prediction_id": latest_prediction.id if latest_prediction else None,
                "prediction_hash": latest_prediction.input_hash if latest_prediction else None,
                "setup_id": latest_setup_id,
                "data_quality": latest_dq[1] if latest_dq else None,
                "signal_as_of": signal_as_of,
            }
        )
        existing = (
            await self.db.execute(
                select(Signal)
                .where(
                    Signal.asset_id == asset.id,
                    Signal.timeframe == "1d",
                    Signal.signal_as_of == signal_as_of,
                    Signal.input_hash == input_hash,
                )
                .order_by(desc(Signal.created_at))
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing and not force_recompute and is_fresh(existing.created_at, freshness_minutes):
            return StageOutcome(
                stage="signals",
                status="reused",
                input_hash=input_hash,
                output_ids={"signal_id": existing.id},
                rows_reused=1,
                freshness_state="fresh",
            )

        from market_ai.signals.signal_builder import SignalBuilder

        result = await SignalBuilder(self.db, timeframe="1d").build(
            asset.id,
            asset.internal_symbol,
            input_hash=input_hash,
            pipeline_run_id=run_id,
            signal_as_of=signal_as_of,
            force_recompute=force_recompute,
        )
        return StageOutcome(
            stage="signals",
            status="success" if result.get("id") else "failed",
            input_hash=input_hash,
            output_ids={"signal_id": result.get("id")},
            rows_inserted=1 if result.get("id") else 0,
            rows_skipped=0 if result.get("id") else 1,
            freshness_state="created",
            error_message=result.get("rejection_reason") if not result.get("id") else None,
        )

    async def _run_paper_readiness_stage(self, asset: Asset) -> StageOutcome:
        latest_signal = (
            await self.db.execute(
                select(Signal).where(Signal.asset_id == asset.id).order_by(desc(Signal.created_at)).limit(1)
            )
        ).scalar_one_or_none()
        executable = bool(latest_signal and latest_signal.signal in ("BUY", "SELL") and latest_signal.action_class == "PASS")
        return StageOutcome(
            stage="paper_readiness",
            status="success" if latest_signal else "skipped",
            output_ids={"signal_id": latest_signal.id if latest_signal else None, "paper_trade_ready": executable},
            rows_reused=1 if latest_signal else 0,
            rows_skipped=0 if latest_signal else 1,
            freshness_state="ready" if executable else "not_ready",
        )

    async def _run_report_stage(self, run_id: str) -> StageOutcome:
        try:
            from market_ai.reporting.generator import ReportGenerator

            report = await ReportGenerator(self.db).generate_daily_report()
            return StageOutcome(
                stage="reports",
                status="success",
                output_ids={"run_id": run_id, "report": report.get("report_id") or report.get("id")},
                rows_inserted=1,
                freshness_state="generated",
            )
        except Exception as exc:
            logger.warning("Pipeline report generation failed: %s", exc)
            return StageOutcome(stage="reports", status="failed", rows_skipped=1, error_message=str(exc))

    async def _record_asset_result(
        self,
        run_id: str,
        asset: Asset | None,
        outcome: StageOutcome,
        started_at: datetime,
    ) -> None:
        result = PipelineAssetResult(
            run_id=run_id,
            asset_id=asset.id if asset else None,
            symbol=asset.internal_symbol if asset else None,
            stage=outcome.stage,
            status=outcome.status,
            input_hash=outcome.input_hash,
            output_ids=outcome.output_ids,
            rows_inserted=outcome.rows_inserted,
            rows_reused=outcome.rows_reused,
            rows_skipped=outcome.rows_skipped,
            freshness_state=outcome.freshness_state,
            error_message=outcome.error_message,
            started_at=started_at,
            completed_at=utc_now(),
        )
        self.db.add(result)
        try:
            await self.db.commit()
        except Exception:
            await self.db.rollback()
            existing = (
                await self.db.execute(
                    select(PipelineAssetResult)
                    .where(
                        PipelineAssetResult.run_id == run_id,
                        PipelineAssetResult.asset_id == (asset.id if asset else None),
                        PipelineAssetResult.stage == outcome.stage,
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()
            if existing:
                existing.status = outcome.status
                existing.input_hash = outcome.input_hash
                existing.output_ids = outcome.output_ids
                existing.rows_inserted = outcome.rows_inserted
                existing.rows_reused = outcome.rows_reused
                existing.rows_skipped = outcome.rows_skipped
                existing.freshness_state = outcome.freshness_state
                existing.error_message = outcome.error_message
                existing.completed_at = utc_now()
                await self.db.commit()
            else:
                raise

    def _apply_outcome_totals(self, run: PipelineRun, outcome: StageOutcome) -> None:
        run.rows_inserted += outcome.rows_inserted
        run.rows_reused += outcome.rows_reused
        run.rows_skipped += outcome.rows_skipped
        if outcome.status == "failed":
            run.failure_count += 1

    async def _publish_progress(self, run: PipelineRun, *, current_symbol: str) -> None:
        try:
            from redis.asyncio import Redis

            redis_client = Redis.from_url(self.settings.redis_url)
            payload = self._run_to_dict(run)
            payload["current_symbol"] = current_symbol
            await redis_client.set(f"task:pipeline:{run.id}", json.dumps(payload, default=str))
            await redis_client.close()
        except Exception as exc:
            logger.debug("Pipeline Redis progress publish skipped: %s", exc)

    def _run_to_dict(self, run: PipelineRun) -> dict[str, Any]:
        return {
            "run_id": run.id,
            "status": run.status,
            "trigger": run.trigger,
            "total_assets": run.total_assets,
            "processed_assets": run.processed_assets,
            "progress_pct": run.progress_pct,
            "rows_inserted": run.rows_inserted,
            "rows_reused": run.rows_reused,
            "rows_skipped": run.rows_skipped,
            "failure_count": run.failure_count,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        }

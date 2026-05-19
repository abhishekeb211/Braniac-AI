"""Single-run batch pipeline API."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import PipelineAssetResult, PipelineRun
from market_ai.db.session import get_db

router = APIRouter()


class PipelineRunRequest(BaseModel):
    symbols: Optional[list[str]] = Field(None, description="Optional symbol subset; defaults to all active assets")
    stages: Optional[list[str]] = Field(None, description="Optional stage subset")
    force_recompute: bool = False
    freshness_minutes: int = Field(1440, ge=1, le=43200)
    include_intraday: bool = False
    generate_report: bool = True


class PipelineRunQueued(BaseModel):
    run_id: str
    status: str
    task_name: str


@router.post("/run", response_model=PipelineRunQueued, status_code=202)
async def enqueue_pipeline_run(payload: PipelineRunRequest) -> PipelineRunQueued:
    from services.worker.tasks.pipeline import run_pipeline_once

    run_id = str(uuid.uuid4())
    task_payload: dict[str, Any] = payload.model_dump()
    task_payload["run_id"] = run_id
    task_payload["trigger"] = "api"
    run_pipeline_once.delay(task_payload)
    return PipelineRunQueued(
        run_id=run_id,
        status="queued",
        task_name="services.worker.tasks.pipeline.run_pipeline_once",
    )


@router.get("/runs/{run_id}")
async def get_pipeline_run(run_id: str, db: AsyncSession = Depends(get_db)):
    run = (
        await db.execute(select(PipelineRun).where(PipelineRun.id == run_id))
    ).scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail=f"Pipeline run '{run_id}' not found.")

    rows = (
        await db.execute(
            select(PipelineAssetResult)
            .where(PipelineAssetResult.run_id == run_id)
            .order_by(PipelineAssetResult.created_at.asc(), PipelineAssetResult.stage.asc())
        )
    ).scalars().all()

    return {
        "run_id": run.id,
        "status": run.status,
        "trigger": run.trigger,
        "requested_symbols": run.requested_symbols or [],
        "requested_stages": run.requested_stages or [],
        "force_recompute": run.force_recompute,
        "freshness_minutes": run.freshness_minutes,
        "include_intraday": run.include_intraday,
        "generate_report": run.generate_report,
        "total_assets": run.total_assets,
        "processed_assets": run.processed_assets,
        "progress_pct": run.progress_pct,
        "rows_inserted": run.rows_inserted,
        "rows_reused": run.rows_reused,
        "rows_skipped": run.rows_skipped,
        "failure_count": run.failure_count,
        "error_message": run.error_message,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "results": [
            {
                "symbol": row.symbol,
                "asset_id": row.asset_id,
                "stage": row.stage,
                "status": row.status,
                "input_hash": row.input_hash,
                "output_ids": row.output_ids or {},
                "rows_inserted": row.rows_inserted,
                "rows_reused": row.rows_reused,
                "rows_skipped": row.rows_skipped,
                "freshness_state": row.freshness_state,
                "error_message": row.error_message,
                "completed_at": row.completed_at.isoformat() if row.completed_at else None,
            }
            for row in rows
        ],
    }

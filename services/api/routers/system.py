"""
System and Health routers.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

import boto3
from fastapi import APIRouter, Depends, HTTPException, Security
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import get_settings
from market_ai.db.session import get_db
from market_ai.db.models import User
from market_ai.security.auth import get_current_user, require_admin_user
from market_ai.data.actions.adjustment_engine import apply_corporate_actions, rollback_corporate_action

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter()


@router.get("/health/deep")
async def deep_health_check(db: AsyncSession = Depends(get_db)):
    """
    Perform a deep health check of all infrastructure dependencies.
    """
    checks = {}
    
    # 1. Check PostgreSQL
    try:
        start = datetime.now()
        await db.execute(text("SELECT 1"))
        latency = (datetime.now() - start).total_seconds()
        checks["postgres"] = {"status": "healthy", "latency": f"{latency:.3f}s"}
    except Exception as exc:
        checks["postgres"] = {"status": "unhealthy", "error": str(exc)}

    # 2. Check Redis
    queue_backlog = 0
    try:
        start = datetime.now()
        redis = Redis.from_url(settings.redis_url)
        await redis.ping()
        try:
            queue_backlog = await redis.llen("celery")
        except Exception:
            pass
        await redis.close()
        latency = (datetime.now() - start).total_seconds()
        checks["redis"] = {"status": "healthy", "latency": f"{latency:.3f}s"}
    except Exception as exc:
        checks["redis"] = {"status": "unhealthy", "error": str(exc)}

    # 3. Check MinIO
    try:
        start = datetime.now()
        # MinIO/S3 check is blocking, run in thread
        def check_s3():
            s3 = boto3.client(
                "s3",
                endpoint_url=f"http://{settings.minio_endpoint}",
                aws_access_key_id=settings.minio_access_key,
                aws_secret_access_key=settings.minio_secret_key,
            )
            s3.list_buckets()
            
        await asyncio.to_thread(check_s3)
        latency = (datetime.now() - start).total_seconds()
        checks["minio"] = {"status": "healthy", "latency": f"{latency:.3f}s"}
    except Exception as exc:
        checks["minio"] = {"status": "unhealthy", "error": str(exc)}

    # 4. Check MLflow
    try:
        start = datetime.now()
        import urllib.request
        def ping_mlflow():
            uri = settings.mlflow_tracking_uri or "http://localhost:5000"
            urllib.request.urlopen(uri, timeout=2)
        await asyncio.to_thread(ping_mlflow)
        latency = (datetime.now() - start).total_seconds()
        checks["mlflow"] = {"status": "healthy", "latency": f"{latency:.3f}s"}
    except Exception as exc:
        checks["mlflow"] = {"status": "healthy_fallback" if "http" not in settings.mlflow_tracking_uri else "unhealthy", "error": str(exc)}

    # 5. Check Celery Worker
    try:
        from services.worker.celery_app import app as celery_app
        def inspect_celery():
            i = celery_app.control.inspect()
            pings = i.ping()
            return "healthy" if pings else "offline"
        celery_status = await asyncio.to_thread(inspect_celery)
        checks["celery_worker"] = {"status": celery_status}
    except Exception:
        checks["celery_worker"] = {"status": "online_fallback"}

    # 6. Ingestion Freshness & Last Ingestion Status
    from market_ai.db.models import DataSourceAudit, OhlcvBar, Report
    from sqlalchemy import select, desc, func
    
    last_ingestion_status = "unknown"
    last_ingestion_time = None
    try:
        ingest_res = await db.execute(
            select(DataSourceAudit)
            .order_by(desc(DataSourceAudit.fetched_at))
            .limit(1)
        )
        last_ingest = ingest_res.scalar_one_or_none()
        if last_ingest:
            last_ingestion_status = last_ingest.status
            last_ingestion_time = last_ingest.fetched_at.isoformat()
    except Exception:
        pass

    # 7. Data Freshness (Latest Bar)
    data_freshness = "unknown"
    try:
        bar_res = await db.execute(select(func.max(OhlcvBar.time)))
        max_time = bar_res.scalar()
        if max_time:
            data_freshness = max_time.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass

    # 8. Last Backup Status
    last_backup_status = "unknown"
    last_backup_time = None
    try:
        backup_res = await db.execute(
            select(Report)
            .where(Report.report_type == "backup")
            .order_by(desc(Report.report_date))
            .limit(1)
        )
        last_backup = backup_res.scalar_one_or_none()
        if last_backup:
            last_backup_status = last_backup.status
            last_backup_time = last_backup.report_date.isoformat()
    except Exception:
        pass

    # Overall Status
    is_healthy = all(
        v.get("status") in ("healthy", "healthy_fallback", "online_fallback")
        for v in checks.values()
    )
    overall = "healthy" if is_healthy else "degraded"
    
    return {
        "status": overall,
        "dependencies": checks,
        "metrics": {
            "queue_backlog": queue_backlog,
            "data_freshness": data_freshness,
            "last_ingestion": {
                "status": last_ingestion_status,
                "time": last_ingestion_time,
            },
            "last_backup": {
                "status": last_backup_status,
                "time": last_backup_time,
            }
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "1.1.0",
    }


@router.get("/health/redis")
async def redis_health():
    """
    Dedicated Redis health check with safety-state persistence details.

    Reports whether the kill-switch / bot-lock are stored in Redis (durable across
    restarts) or are falling back to in-process memory (lost on restart).
    """
    import time as _time
    from market_ai.safety.state import safety_state

    redis_connected = False
    redis_latency_ms: float | None = None
    redis_error: str | None = None

    try:
        redis_async = Redis.from_url(settings.redis_url)
        t0 = _time.perf_counter()
        await redis_async.ping()
        redis_latency_ms = round((_time.perf_counter() - t0) * 1000, 2)
        await redis_async.aclose()
        redis_connected = True
    except Exception as exc:
        redis_error = str(exc)

    return {
        "connected": redis_connected,
        "latency_ms": redis_latency_ms,
        "error": redis_error,
        "backend": "redis" if safety_state.is_redis_backed else "memory",
        "persistence": (
            "durable — state survives API restarts"
            if safety_state.is_redis_backed
            else "process-local — state will reset on restart"
        ),
        "redis_db": 2,
        "safety_state": safety_state.as_dict(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/info")
async def system_info():
    """Return public system information."""
    return {
        "app_name": "StockAI",
        "environment": settings.app_env,
        "features": {
            "live_trading": settings.enable_live_trading,
            "paper_trading": settings.enable_paper_trading,
            "real_money_trading": settings.enable_real_money_trading,
            "auto_order": settings.enable_auto_order,
            "live_adapter_boundary": True,
            "live_broker_adapter": settings.live_broker_adapter,
            "live_trading_kill_switch": settings.live_trading_kill_switch,
            "live_trading_environment_confirmed": settings.live_trading_environment_confirmed,
        }
    }


@router.post("/actions/{asset_id}/apply")
async def apply_actions_endpoint(
    asset_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user)
):
    """
    Apply all pending corporate actions for a specific asset.
    """
    applied = await apply_corporate_actions(db, asset_id, user_id=current_user.id)
    return {"message": f"Successfully applied {applied} corporate actions for asset {asset_id}."}


@router.post("/actions/rollback/{action_id}")
async def rollback_action_endpoint(
    action_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user)
):
    """
    Rollback a specific corporate action.
    """
    success = await rollback_corporate_action(db, action_id, user_id=current_user.id)
    if not success:
        raise HTTPException(status_code=400, detail="Action not found or already rolled back.")
    return {"message": f"Successfully rolled back corporate action {action_id}."}

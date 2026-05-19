"""
FastAPI application entry point.
"""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException, Security, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, make_asgi_app

from config.settings import get_settings
from services.api.routers import (
    assets,
    audit,
    features,
    ingest,
    models,
    predictions,
    reasoning,
    signals,
    system,
    backtest,
    portfolio,
    auth,
    reports,
    governance,
    setups,
    automation,
    alerts,
    paper_trades,
    sentiment,
    pipeline,
    market_data,
    charts,
    orders,
    advanced_orders,
    options,
    scanners,
    risk,
    providers,
)
from market_ai.security.auth import get_current_user


settings = get_settings()
logger = logging.getLogger(__name__)

# ── Prometheus metrics ────────────────────────────────────────────────────────
REQUEST_COUNT = Counter(
    "stockai_http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "stockai_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "endpoint"],
)
CELERY_TASK_COUNT = Counter(
    "stockai_celery_tasks_total",
    "Total Celery tasks executed",
    ["task_name", "status"],
)
DURATION_METRIC = Histogram(
    "stockai_duration_seconds",
    "Duration of pipeline stages (ingestion, indicator, pattern, backtest, signals, training)",
    ["operation"],
)
BACKUP_STATUS = Counter(
    "stockai_backup_total",
    "Database backup executions",
    ["status"],
)
DRIFT_SCORE = Histogram(
    "stockai_drift_score",
    "Feature and prediction drift indicators",
    ["feature_name"],
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("StockAI API starting (env=%s)", settings.app_env)
    import os
    if not os.path.exists("scratch/system_bootstrap_complete.lock"):
        logger.info("First application startup detected! Triggering automatic permanent timeframe bootstrapping...")
        try:
            from services.worker.tasks.bootstrap_history import bootstrap_all_assets_from_inception
            bootstrap_all_assets_from_inception.delay()
        except Exception as exc:
            logger.error("Failed to enqueue automatic bootstrapping task: %s", exc)
    yield
    logger.info("StockAI API shutting down")


app = FastAPI(
    title="StockAI - Local Market Research Platform",
    version="0.1.0",
    description=(
        "Research-grade AI platform for US equities, Indian equities, indices, "
        "and crypto with a fail-closed live adapter boundary."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)


# ── Request logging + metrics middleware ──────────────────────────────────────
@app.middleware("http")
async def log_and_measure(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    endpoint = request.url.path
    REQUEST_COUNT.labels(
        method=request.method, endpoint=endpoint, status=response.status_code
    ).inc()
    REQUEST_LATENCY.labels(method=request.method, endpoint=endpoint).observe(elapsed)
    logger.info("%s %s  %d  %.3fs", request.method, endpoint, response.status_code, elapsed)
    return response


# ── Global error handler ──────────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# ── Prometheus metrics endpoint ───────────────────────────────────────────────
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok", "env": settings.app_env}


# ── API v1 routers ────────────────────────────────────────────────────────────
# Global dependency for API Key on all production routers
deps = [Depends(get_current_user)] if settings.app_env not in ("development", "local", "testing") else []

app.include_router(auth.router,        prefix="/api/v1/auth",        tags=["auth"])
app.include_router(assets.router,      prefix="/api/v1/assets",      tags=["assets"],      dependencies=deps)
app.include_router(ingest.router,      prefix="/api/v1/ingest",       tags=["ingest"],      dependencies=deps)
app.include_router(features.router,    prefix="/api/v1/features",     tags=["features"],    dependencies=deps)
app.include_router(models.router,      prefix="/api/v1/models",       tags=["models"],      dependencies=deps)
app.include_router(predictions.router, prefix="/api/v1/predictions",  tags=["predictions"], dependencies=deps)
app.include_router(reasoning.router,   prefix="/api/v1/reasoning",    tags=["reasoning"],   dependencies=deps)
app.include_router(audit.router,       prefix="/api/v1/audit",        tags=["audit"],       dependencies=deps)
app.include_router(system.router,      prefix="/api/v1/system",       tags=["system"],      dependencies=deps)
app.include_router(backtest.router,    prefix="/api/v1/backtest",     tags=["backtest"],    dependencies=deps)
app.include_router(portfolio.router,   prefix="/api/v1/portfolio",    tags=["portfolio"],   dependencies=deps)
app.include_router(signals.router,     prefix="/api/v1/signals",      tags=["signals"],     dependencies=deps)
app.include_router(reports.router,     prefix="/api/v1/reports",      tags=["reports"],     dependencies=deps)
app.include_router(governance.router,  prefix="/api/v1/governance",   tags=["governance"],  dependencies=deps)
app.include_router(setups.router,      prefix="/api/v1/setups",      tags=["setups"],      dependencies=deps)
app.include_router(automation.router,  prefix="/api/v1/automation",  tags=["automation"],  dependencies=deps)
app.include_router(alerts.router,      prefix="/api/v1/alerts",      tags=["alerts"],      dependencies=deps)
app.include_router(paper_trades.router, prefix="/api/v1/paper-trades", tags=["paper-trades"], dependencies=deps)
app.include_router(sentiment.router,   prefix="/api/v1/sentiment",    tags=["sentiment"],    dependencies=deps)
app.include_router(pipeline.router,    prefix="/api/v1/pipeline",     tags=["pipeline"],     dependencies=deps)
app.include_router(market_data.router, prefix="/api/v1/market-data",  tags=["market-data"],  dependencies=deps)
app.include_router(charts.router,      prefix="/api/v1/charts",       tags=["charts"],       dependencies=deps)
app.include_router(orders.router,      prefix="/api/v1/orders",       tags=["orders"],       dependencies=deps)
app.include_router(advanced_orders.router, prefix="/api/v1/advanced-orders", tags=["advanced-orders"], dependencies=deps)
app.include_router(options.router,     prefix="/api/v1/options",      tags=["options"],      dependencies=deps)
app.include_router(scanners.router,    prefix="/api/v1/scanners",     tags=["scanners"],     dependencies=deps)
app.include_router(risk.router,        prefix="/api/v1/risk",         tags=["risk"],         dependencies=deps)
app.include_router(providers.router,   prefix="/api/v1/providers",    tags=["providers"],    dependencies=deps)

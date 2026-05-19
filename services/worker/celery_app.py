"""
Celery application factory.

Broker  : Redis
Backend : Redis

All tasks are registered via auto-discovery of the tasks/ package.
"""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from config.settings import get_settings

settings = get_settings()

app = Celery(
    "stockai",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "services.worker.tasks.ingest_us_equities",
        "services.worker.tasks.ingest_indian_equities",
        "services.worker.tasks.ingest_crypto",
        "services.worker.tasks.validate_india_eod",
        "services.worker.tasks.check_drift",
        "services.worker.tasks.maintenance",
        "services.worker.tasks.training",
        "services.worker.tasks.generate_signals",
        "services.worker.tasks.corporate_actions",
        "services.worker.tasks.find_setups",
        "services.worker.tasks.ingest_news",
        "services.worker.tasks.generate_reports",
        "services.worker.tasks.auto_trader",
        "services.worker.tasks.auto_sync",
        "services.worker.tasks.pipeline",
        "services.worker.tasks.bootstrap_history",
        "services.worker.tasks.alerts",
    ],
)

app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    worker_prefetch_multiplier=1,
)

# ── Scheduled tasks (Celery Beat) ─────────────────────────────────────────────
app.conf.beat_schedule = {
    # US equities: run after NYSE close (Mon-Fri 21:00 UTC = ~5pm ET)
    "ingest-us-equities-daily": {
        "task": "services.worker.tasks.ingest_us_equities.ingest_all_us_equities",
        "schedule": crontab(hour=21, minute=0, day_of_week="1-5"),
    },
    # Indian equities: run after NSE close (Mon-Fri 10:30 UTC = 4pm IST)
    "ingest-india-equities-daily": {
        "task": "services.worker.tasks.ingest_indian_equities.ingest_all_india_equities",
        "schedule": crontab(hour=10, minute=30, day_of_week="1-5"),
    },
    # Crypto: run every 4 hours (24/7)
    "ingest-crypto-4h": {
        "task": "services.worker.tasks.ingest_crypto.ingest_all_crypto",
        "schedule": crontab(minute=0, hour="*/4"),
    },
    # India EOD validation: run 1 hour after India ingestion
    "validate-india-eod-daily": {
        "task": "services.worker.tasks.validate_india_eod.validate_india_eod",
        "schedule": crontab(hour=11, minute=30, day_of_week="1-5"),
    },
    # Feature drift check: daily at 02:00 UTC (after overnight ingestion)
    "check-feature-drift-daily": {
        "task": "services.worker.tasks.check_drift.run_drift_check",
        "schedule": crontab(hour=2, minute=0),
    },
    # Database backup: daily at 03:00 UTC
    "database-backup-daily": {
        "task": "services.worker.tasks.maintenance.run_db_backup",
        "schedule": crontab(hour=3, minute=0),
    },
    # Weekly retraining: Sunday at 04:00 UTC
    "model-retraining-weekly": {
        "task": "services.worker.tasks.training.retrain_all_models",
        "schedule": crontab(hour=4, minute=0, day_of_week="0"),
        "args": (30, 5),  # 30 trials, 5 splits
    },
    # Daily intelligence report: 06:00 UTC
    "generate-daily-report": {
        "task": "tasks.generate_daily_report",
        "schedule": crontab(hour=6, minute=0),
    },
    # Coordinated single-run research pipeline. Legacy jobs stay registered
    # for compatibility, but this is the preferred once-per-day batch path.
    "single-run-pipeline-daily": {
        "task": "services.worker.tasks.pipeline.run_pipeline_once",
        "schedule": crontab(hour=12, minute=15),
        "args": (
            {
                "symbols": None,
                "stages": None,
                "force_recompute": False,
                "freshness_minutes": 1440,
                "include_intraday": False,
                "generate_report": True,
                "trigger": "beat",
            },
        ),
    },
    # Setup Generation: daily at 11:00 UTC (before signals)
    "scan-and-generate-setups": {
        "task": "services.worker.tasks.find_setups.scan_and_generate_setups",
        "schedule": crontab(hour=11, minute=0),
    },
    # Periodic News Ingestion (every 4 hours)
    "periodic-news-ingestion": {
        "task": "tasks.ingest_news",
        "schedule": crontab(minute=0, hour="*/4"),
    },
    # Signal generation: daily at 12:00 UTC (after India + US pre-market + indicators)
    "generate-daily-signals": {
        "task": "services.worker.tasks.generate_signals.generate_daily_signals",
        "schedule": crontab(hour=12, minute=0),
    },
    # Corporate Actions processing: daily at 23:00 UTC
    "process-corporate-actions-daily": {
        "task": "services.worker.tasks.corporate_actions.process_pending_actions",
        "schedule": crontab(hour=23, minute=0),
    },
    # ── Auto Paper Trading Bot ────────────────────────────────────────────
    # Removed periodic polling. Triggered via event/pipeline now.

    # ── Alerts and Notifications ──────────────────────────────────────────
    "evaluate-alerts-every-minute": {
        "task": "evaluate_alerts",
        "schedule": crontab(minute="*/1"),
    },
}

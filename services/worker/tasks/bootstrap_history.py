"""
Celery task: Automatically bootstrap and permanently store all timeframes
(5m, 10m, 15m, 1h, 4h, 1d, 1wk, 1mo) from stock inception.

Enqueued automatically on first app startup via FastAPI lifespan.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from services.worker.celery_app import app
from market_ai.data.assets.symbol_registry import ALL_ASSETS
from market_ai.data.training_store import TrainingDataStore

logger = logging.getLogger(__name__)


@app.task(name="services.worker.tasks.bootstrap_history.bootstrap_all_assets_from_inception", bind=True, max_retries=3)
def bootstrap_all_assets_from_inception(self):
    """Iterate all registered assets and sync all target timeframes from exchange inception."""
    logger.info("Starting automatic permanent inception-to-date timeframe bootstrapping...")
    store = TrainingDataStore()
    
    target_timeframes = ["5m", "10m", "15m", "1h", "4h", "1d", "1wk", "1mo"]
    total_saved = 0

    for asset in ALL_ASSETS:
        symbol = asset.get("yahoo_symbol")
        if not symbol:
            continue

        logger.info(f"Bootstrapping historical data for {symbol} across all timeframes...")
        for tf in target_timeframes:
            try:
                rows = store.sync_from_api(symbol, tf, days=0)
                total_saved += rows
                logger.info(f"Bootstrap {symbol} ({tf}): cached {rows} bars.")
            except Exception as exc:
                logger.error(f"Bootstrap failed for {symbol} ({tf}): {exc}", exc_info=True)

    # Write completion lock to prevent re-execution on subsequent startups
    lock_dir = Path("scratch")
    lock_dir.mkdir(exist_ok=True)
    lock_file = lock_dir / "system_bootstrap_complete.lock"
    lock_file.write_text("bootstrap_complete=true\n")
    logger.info(f"Bootstrap completed successfully! Total historical bars permanently cached: {total_saved}")
    return {"status": "completed", "total_saved": total_saved}

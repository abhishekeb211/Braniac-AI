import asyncio
import time
import logging
from sqlalchemy import select

from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import Asset
from market_ai.signals.signal_builder import SignalBuilder

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("stress_test")

async def stress_task(task_id: int, asset_id: int, symbol: str):
    """Single worker task for stress test."""
    try:
        async with AsyncSessionLocal() as db:
            builder = SignalBuilder(db, timeframe="1d")
            start = time.perf_counter()
            # We don't care about result, just execution stability
            await builder.build(asset_id, symbol)
            latency = time.perf_counter() - start
            return True, latency
    except Exception as exc:
        logger.error(f"Task {task_id} failed: {exc}")
        return False, 0

async def run_stress_test(concurrency: int = 50):
    """
    Runs many signal generations concurrently to stress the DB pool and memory.
    """
    logger.info(f"Starting Stress Test with concurrency={concurrency}...")
    
    async with AsyncSessionLocal() as db:
        # Get a sample asset
        asset = (await db.execute(select(Asset).limit(1))).scalar_one_or_none()
        if not asset:
            logger.error("No assets found in DB to stress test.")
            return

    tasks = [stress_task(i, asset.id, asset.internal_symbol) for i in range(concurrency)]
    
    start_time = time.perf_counter()
    results = await asyncio.gather(*tasks)
    total_time = time.perf_counter() - start_time
    
    successes = [r for r in results if r[0]]
    latencies = [r[1] for r in results if r[0]]
    
    logger.info("-" * 40)
    logger.info(f"STRESS TEST RESULTS")
    logger.info(f"Concurrency:    {concurrency}")
    logger.info(f"Success Rate:   {len(successes)}/{concurrency}")
    if latencies:
        logger.info(f"Avg Latency:    {sum(latencies)/len(latencies):.4f}s")
        logger.info(f"Max Latency:    {max(latencies):.4f}s")
    logger.info(f"Total Time:     {total_time:.4f}s")
    logger.info("-" * 40)

if __name__ == "__main__":
    import sys
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    asyncio.run(run_stress_test(n))

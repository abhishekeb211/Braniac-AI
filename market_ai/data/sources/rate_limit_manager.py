"""
Shared rate-limit manager for all data source clients.

Each source registers its own limit (calls per minute).
The manager uses a token-bucket style approach backed by Redis
so limits are respected across multiple worker processes.

Fallback: if Redis is unavailable, falls back to in-process tracking
with a warning log (acceptable for single-worker dev environments).
"""

from __future__ import annotations

import time
import threading
import logging
from collections import deque
from typing import Optional

import redis as redis_lib

from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Calls-per-minute limits per source (conservative defaults)
SOURCE_LIMITS: dict[str, int] = {
    "yfinance": 60,          # unofficial; be respectful
    "alpha_vantage": 0.4,    # 25/day ≈ 0.4/min; use only for enrichment
    "finnhub": 60,           # free tier documented at 60/min
    "twelvedata": 13,        # 800/day ≈ 13/min conservative cap
    "polygon": 5,            # free tier commonly 5/min
    "tiingo": 1,             # 1k/day ≈ 0.7/min conservative cap
    "eodhd": 1,              # 20/day ≈ 0.01/min conservative cap
    "coingecko": 10,         # free public tier
    "ccxt_binance": 120,
    "ccxt_kraken": 60,
    "ccxt_coinbase": 30,
    "coingecko_pro": 500,
    "angel_smartapi": 60,
    "zerodha": 60,
    "bse_bhavcopy": 5,       # file download; no hammering
    "fred": 30,
}


class RateLimitManager:
    """
    Thread-safe, optionally Redis-backed rate limiter.

    Usage:
        manager = RateLimitManager()
        manager.wait_if_needed("yfinance")
        # ... make the API call
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._call_times: dict[str, deque[float]] = {}
        self._redis: Optional[redis_lib.Redis] = None
        self._redis_available = False
        self._try_connect_redis()

    def _try_connect_redis(self) -> None:
        try:
            client = redis_lib.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                db=1,
                socket_connect_timeout=2,
            )
            client.ping()
            self._redis = client
            self._redis_available = True
        except Exception:
            logger.warning(
                "Redis unavailable for RateLimitManager — falling back to in-process tracking."
            )

    def wait_if_needed(self, source: str) -> None:
        """Block until the source rate limit allows the next call."""
        limit_per_min = SOURCE_LIMITS.get(source, 60)
        if limit_per_min <= 0:
            return

        min_interval = 60.0 / limit_per_min

        if self._redis_available:
            self._redis_wait(source, min_interval)
        else:
            self._inprocess_wait(source, min_interval)

    def _inprocess_wait(self, source: str, min_interval: float) -> None:
        with self._lock:
            now = time.monotonic()
            if source not in self._call_times:
                self._call_times[source] = deque()
            times = self._call_times[source]
            # Remove times older than 60s
            cutoff = now - 60.0
            while times and times[0] < cutoff:
                times.popleft()
            if times:
                elapsed = now - times[-1]
                if elapsed < min_interval:
                    time.sleep(min_interval - elapsed)
            self._call_times[source].append(time.monotonic())

    def _redis_wait(self, source: str, min_interval: float) -> None:
        key = f"ratelimit:{source}:last_call"
        while True:
            now = time.time()
            last = self._redis.get(key)
            if last is None:
                self._redis.set(key, now, ex=120)
                return
            elapsed = now - float(last)
            if elapsed >= min_interval:
                self._redis.set(key, now, ex=120)
                return
            sleep_for = min_interval - elapsed
            time.sleep(sleep_for)


# Module-level singleton — shared across all source clients in the same process
_rate_manager: Optional[RateLimitManager] = None


def get_rate_manager() -> RateLimitManager:
    global _rate_manager
    if _rate_manager is None:
        _rate_manager = RateLimitManager()
    return _rate_manager

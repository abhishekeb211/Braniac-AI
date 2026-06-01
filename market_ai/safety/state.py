"""
Safety state manager for kill-switch and bot-lock persistence.

Persists global safety flags to Redis so state survives API restarts and is
consistent across multiple worker processes.

Falls back to in-process memory if Redis is unavailable (same pattern as
RateLimitManager) — suitable for single-worker development environments.
"""

from __future__ import annotations

import logging
import threading
from typing import Optional

import redis as redis_lib

from config.settings import get_settings

logger = logging.getLogger(__name__)

_REDIS_DB = 2
_KILL_SWITCH_KEY = "safety:kill_switch_active"
_BOT_LOCK_KEY = "safety:bot_lock_active"


class SafetyStateManager:
    """
    Redis-backed global safety state (kill-switch + bot-lock) with in-memory fallback.

    Singleton — access via the module-level ``safety_state`` instance.
    """

    _instance: Optional["SafetyStateManager"] = None
    _class_lock = threading.Lock()

    def __new__(cls) -> "SafetyStateManager":
        if cls._instance is None:
            with cls._class_lock:
                if cls._instance is None:
                    inst = super().__new__(cls)
                    inst._initialized = False
                    cls._instance = inst
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:  # type: ignore[has-type]
            return
        self._initialized = True
        self._redis: Optional[redis_lib.Redis] = None
        self._redis_available = False
        self._memory: dict[str, bool] = {
            _KILL_SWITCH_KEY: False,
            _BOT_LOCK_KEY: False,
        }
        self._try_connect_redis()

    def _try_connect_redis(self) -> None:
        try:
            settings = get_settings()
            client: redis_lib.Redis = redis_lib.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                db=_REDIS_DB,
                socket_connect_timeout=2,
                decode_responses=True,
            )
            client.ping()
            self._redis = client
            self._redis_available = True
            logger.info("SafetyStateManager: connected to Redis (db=%d).", _REDIS_DB)
        except Exception:
            logger.warning(
                "SafetyStateManager: Redis unavailable — safety state is process-local "
                "(will reset on restart). Start Redis to enable persistence."
            )

    def _get(self, key: str) -> bool:
        if self._redis_available and self._redis is not None:
            try:
                val = self._redis.get(key)
                result = val == "1"
                self._memory[key] = result  # keep in-memory in sync
                return result
            except Exception as exc:
                logger.warning("SafetyStateManager: Redis read failed (%s), using in-memory.", exc)
        return self._memory.get(key, False)

    def _set(self, key: str, value: bool) -> None:
        self._memory[key] = value
        if self._redis_available and self._redis is not None:
            try:
                self._redis.set(key, "1" if value else "0")
            except Exception as exc:
                logger.warning(
                    "SafetyStateManager: Redis write failed for key %s (%s) — "
                    "in-memory state updated but may not survive restart.",
                    key, exc,
                )

    @property
    def kill_switch_active(self) -> bool:
        """True when the emergency kill-switch is engaged."""
        return self._get(_KILL_SWITCH_KEY)

    @kill_switch_active.setter
    def kill_switch_active(self, value: bool) -> None:
        self._set(_KILL_SWITCH_KEY, value)

    @property
    def bot_lock_active(self) -> bool:
        """True when bot parameter changes are globally locked."""
        return self._get(_BOT_LOCK_KEY)

    @bot_lock_active.setter
    def bot_lock_active(self, value: bool) -> None:
        self._set(_BOT_LOCK_KEY, value)

    def as_dict(self) -> dict[str, bool]:
        return {
            "kill_switch_active": self.kill_switch_active,
            "bot_lock_active": self.bot_lock_active,
        }

    @property
    def is_redis_backed(self) -> bool:
        return self._redis_available


# Module-level singleton — import this in routers and services.
safety_state = SafetyStateManager()

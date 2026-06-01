"""
Unit tests for market_ai/safety/state.py — SafetyStateManager.

Covers:
- Singleton pattern
- Default flag values
- In-memory read/write round-trips
- Redis-unavailable fallback
- Redis read/write error fallback
- as_dict() / is_redis_backed
"""
from __future__ import annotations

import pytest
from unittest import mock


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fresh_manager():
    """Return a fresh (non-singleton) SafetyStateManager for isolation."""
    from market_ai.safety import state as state_mod

    # Reset the singleton so each test gets a clean instance
    original = state_mod.SafetyStateManager._instance
    state_mod.SafetyStateManager._instance = None

    with mock.patch("redis.Redis") as mock_redis_cls:
        mock_redis_cls.return_value.ping.side_effect = ConnectionRefusedError("no redis")
        mgr = state_mod.SafetyStateManager()

    # Restore the module-level singleton after creation
    state_mod.SafetyStateManager._instance = original
    return mgr


# ── Singleton ─────────────────────────────────────────────────────────────────

def test_singleton_returns_same_instance():
    """Two SafetyStateManager() calls must return the identical object."""
    from market_ai.safety.state import SafetyStateManager
    a = SafetyStateManager()
    b = SafetyStateManager()
    assert a is b


# ── Default values ─────────────────────────────────────────────────────────────

def test_kill_switch_default_false():
    mgr = _fresh_manager()
    assert mgr.kill_switch_active is False


def test_bot_lock_default_false():
    mgr = _fresh_manager()
    assert mgr.bot_lock_active is False


# ── In-memory read/write ───────────────────────────────────────────────────────

def test_set_kill_switch_true():
    mgr = _fresh_manager()
    mgr.kill_switch_active = True
    assert mgr.kill_switch_active is True


def test_set_kill_switch_false_resets():
    mgr = _fresh_manager()
    mgr.kill_switch_active = True
    mgr.kill_switch_active = False
    assert mgr.kill_switch_active is False


def test_set_bot_lock_true():
    mgr = _fresh_manager()
    mgr.bot_lock_active = True
    assert mgr.bot_lock_active is True


def test_set_bot_lock_false_resets():
    mgr = _fresh_manager()
    mgr.bot_lock_active = True
    mgr.bot_lock_active = False
    assert mgr.bot_lock_active is False


# ── as_dict ───────────────────────────────────────────────────────────────────

def test_as_dict_returns_both_flags():
    mgr = _fresh_manager()
    mgr.kill_switch_active = True
    mgr.bot_lock_active = False
    d = mgr.as_dict()
    assert d == {"kill_switch_active": True, "bot_lock_active": False}


# ── Redis fallback ────────────────────────────────────────────────────────────

def test_redis_unavailable_falls_back_to_memory():
    """When Redis cannot be reached, ops succeed using in-process memory."""
    mgr = _fresh_manager()
    assert mgr.is_redis_backed is False
    # Read/write must still work
    mgr.kill_switch_active = True
    assert mgr.kill_switch_active is True


def test_redis_read_error_falls_back_to_memory():
    """If Redis.get raises mid-operation, fall back to cached memory value."""
    from market_ai.safety import state as state_mod
    state_mod.SafetyStateManager._instance = None

    with mock.patch("redis.Redis") as mock_redis_cls:
        mock_client = mock.MagicMock()
        mock_client.ping.return_value = True
        mock_client.get.side_effect = Exception("connection reset")
        mock_redis_cls.return_value = mock_client

        mgr = state_mod.SafetyStateManager()

    state_mod.SafetyStateManager._instance = None  # reset singleton
    # Memory default is False; Redis read fails → should return False
    assert mgr.kill_switch_active is False


def test_redis_write_error_still_updates_memory():
    """If Redis.set raises, in-memory state is still updated."""
    from market_ai.safety import state as state_mod
    state_mod.SafetyStateManager._instance = None

    with mock.patch("redis.Redis") as mock_redis_cls:
        mock_client = mock.MagicMock()
        mock_client.ping.return_value = True
        mock_client.set.side_effect = Exception("write error")
        mock_client.get.return_value = "0"
        mock_redis_cls.return_value = mock_client

        mgr = state_mod.SafetyStateManager()

    state_mod.SafetyStateManager._instance = None  # reset singleton
    mgr.kill_switch_active = True
    # Memory must reflect the write even though Redis failed
    assert mgr._memory["safety:kill_switch_active"] is True

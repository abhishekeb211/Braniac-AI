"""
Unit tests for config/settings.py — JWT secret key model_validator
and new fields introduced in the 2026-06-01 security fixes.

Uses monkeypatching to bypass @lru_cache so each test gets a fresh
Settings instance.
"""
from __future__ import annotations

import logging
import pytest
from unittest import mock


def _make_settings(**overrides):
    """Create a Settings instance bypassing lru_cache."""
    from config import settings as settings_mod

    env = {
        "APP_ENV": "local",
        "DATABASE_URL": "postgresql+asyncpg://user:pass@localhost/db",
        "SECRET_KEY": "a_very_long_and_random_secret_key_that_is_safe_32",
        **overrides,
    }
    # Import Settings class directly (not the cached singleton)
    from config.settings import Settings
    with mock.patch.dict("os.environ", env, clear=False):
        return Settings(**{k.lower(): v for k, v in env.items()})


# ── Field existence ───────────────────────────────────────────────────────────

def test_angel_mpin_field_exists():
    s = _make_settings(ANGEL_MPIN="123456")
    assert hasattr(s, "angel_mpin")
    assert s.angel_mpin == "123456"


def test_angel_mpin_default_is_empty():
    s = _make_settings()
    assert s.angel_mpin == ""


def test_use_synthetic_data_field_exists():
    s = _make_settings(USE_SYNTHETIC_DATA="true")
    assert hasattr(s, "use_synthetic_data")
    assert s.use_synthetic_data is True


def test_use_synthetic_data_default_false():
    s = _make_settings()
    assert s.use_synthetic_data is False


# ── JWT secret key validator — dev/local environments ─────────────────────────

def test_dev_env_empty_secret_logs_warning(caplog):
    with caplog.at_level(logging.WARNING, logger="config.settings"):
        s = _make_settings(APP_ENV="local", SECRET_KEY="")
    assert any("SECRET_KEY" in msg for msg in caplog.messages), (
        "Expected a WARNING about SECRET_KEY being empty in local env"
    )


def test_dev_env_old_placeholder_logs_warning(caplog):
    with caplog.at_level(logging.WARNING, logger="config.settings"):
        s = _make_settings(APP_ENV="development", SECRET_KEY="super_secret_dev_key_for_jwt")
    assert any("SECRET_KEY" in msg for msg in caplog.messages)


def test_valid_secret_no_warning(caplog):
    with caplog.at_level(logging.WARNING, logger="config.settings"):
        _make_settings(APP_ENV="local", SECRET_KEY="totally_random_key_that_is_definitely_safe!")
    secret_warnings = [m for m in caplog.messages if "SECRET_KEY" in m]
    assert secret_warnings == [], f"Unexpected warnings: {secret_warnings}"


# ── JWT secret key validator — production environment ─────────────────────────

def test_prod_env_empty_secret_raises():
    from config.settings import Settings
    with pytest.raises((ValueError, Exception)):
        _make_settings(APP_ENV="production", SECRET_KEY="")


def test_prod_env_old_placeholder_raises():
    with pytest.raises((ValueError, Exception)):
        _make_settings(APP_ENV="production", SECRET_KEY="super_secret_dev_key_for_jwt")


def test_prod_env_valid_secret_passes():
    s = _make_settings(APP_ENV="production", SECRET_KEY="prod_safe_key_long_enough_to_pass_validation!")
    assert s.secret_key != ""

"""
Tests for market_ai.notifications.dispatcher — NotificationDispatcher.
"""

from __future__ import annotations

from unittest import mock
import pytest

from market_ai.notifications.dispatcher import NotificationDispatcher, get_dispatcher


def _make_dispatcher(
    webhook_url: str = "",
    telegram_bot_token: str = "",
    telegram_chat_id: str = "",
) -> NotificationDispatcher:
    d = NotificationDispatcher.__new__(NotificationDispatcher)
    mock_settings = mock.MagicMock()
    mock_settings.webhook_url = webhook_url
    mock_settings.telegram_bot_token = telegram_bot_token
    mock_settings.telegram_chat_id = telegram_chat_id
    d._settings = mock_settings
    return d


@pytest.mark.asyncio
async def test_dispatch_console_only_by_default():
    """When no webhook / telegram configured, only console channel fires."""
    d = _make_dispatcher()
    result = await d.dispatch("Test alert", rule_name="r1", price=100.0)
    assert result == {"console": True}


@pytest.mark.asyncio
async def test_dispatch_console_always_returns_true():
    d = _make_dispatcher()
    result = await d.dispatch("hello")
    assert result["console"] is True


@pytest.mark.asyncio
async def test_dispatch_webhook_called_when_url_set():
    d = _make_dispatcher(webhook_url="http://example.com/hook")
    with mock.patch.object(d, "_send_webhook", return_value=True) as mock_wh:
        result = await d.dispatch("Alert!", rule_name="r2", price=200.0)
    mock_wh.assert_called_once()
    assert result["webhook"] is True


@pytest.mark.asyncio
async def test_dispatch_telegram_called_when_credentials_set():
    d = _make_dispatcher(telegram_bot_token="bot:token", telegram_chat_id="123456")
    with mock.patch.object(d, "_send_telegram", return_value=True) as mock_tg:
        result = await d.dispatch("Alert!", rule_name="r3")
    mock_tg.assert_called_once_with("Alert!")
    assert result["telegram"] is True


@pytest.mark.asyncio
async def test_webhook_failure_returns_false_not_raises():
    d = _make_dispatcher(webhook_url="http://example.com/hook")
    with mock.patch.object(d, "_send_webhook", return_value=False):
        result = await d.dispatch("msg")
    assert result["webhook"] is False


@pytest.mark.asyncio
async def test_telegram_failure_returns_false_not_raises():
    d = _make_dispatcher(telegram_bot_token="tok", telegram_chat_id="999")
    with mock.patch.object(d, "_send_telegram", return_value=False):
        result = await d.dispatch("msg")
    assert result["telegram"] is False


@pytest.mark.asyncio
async def test_all_channels_fired():
    d = _make_dispatcher(
        webhook_url="http://x.com",
        telegram_bot_token="tok",
        telegram_chat_id="1",
    )
    with (
        mock.patch.object(d, "_send_webhook", return_value=True),
        mock.patch.object(d, "_send_telegram", return_value=True),
    ):
        result = await d.dispatch("msg")
    assert set(result.keys()) == {"console", "webhook", "telegram"}
    assert all(result.values())


def test_get_dispatcher_returns_singleton():
    d1 = get_dispatcher()
    d2 = get_dispatcher()
    assert d1 is d2

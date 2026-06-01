"""
Notification dispatcher for automation rule alerts.

Supports three channels, all configured via environment variables /
``config/settings.py``:

  console   — always active; logs at INFO level
  webhook   — POST JSON payload to ``settings.webhook_url``
  telegram  — send message via Telegram Bot API using
               ``settings.telegram_bot_token`` + ``settings.telegram_chat_id``

Usage (from rule_engine or anywhere else)::

    dispatcher = get_dispatcher()
    await dispatcher.dispatch(
        message="AAPL crossed ₹150 (Rule: price-alert)",
        rule_name="price-alert",
        price=150.0,
    )
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from config.settings import get_settings

logger = logging.getLogger("notifications.dispatcher")

_TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"


class NotificationDispatcher:
    """
    Dispatch rule-engine alert notifications to configured channels.

    All channels degrade gracefully — a channel failure is logged as a
    warning but never raises, so the caller's flow is unaffected.
    """

    def __init__(self) -> None:
        self._settings = get_settings()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def dispatch(
        self,
        message: str,
        rule_name: str = "",
        price: float | None = None,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, bool]:
        """
        Send ``message`` to all enabled channels.

        Returns a dict of ``{channel: success}`` so callers can audit
        which channels fired.
        """
        payload = self._build_payload(message, rule_name, price, extra)
        results: dict[str, bool] = {}

        # Channel 1 — console (always on)
        results["console"] = self._send_console(message, rule_name, price)

        # Channel 2 — webhook
        if self._settings.webhook_url:
            results["webhook"] = await self._send_webhook(payload)

        # Channel 3 — Telegram
        if self._settings.telegram_bot_token and self._settings.telegram_chat_id:
            results["telegram"] = await self._send_telegram(message)

        return results

    # ------------------------------------------------------------------
    # Private channel implementations
    # ------------------------------------------------------------------

    def _build_payload(
        self,
        message: str,
        rule_name: str,
        price: float | None,
        extra: dict[str, Any] | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "message": message,
            "rule_name": rule_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if price is not None:
            payload["price"] = price
        if extra:
            payload.update(extra)
        return payload

    def _send_console(self, message: str, rule_name: str, price: float | None) -> bool:
        price_str = f" @ {price}" if price is not None else ""
        logger.info("ALERT [%s]%s — %s", rule_name, price_str, message)
        return True

    async def _send_webhook(self, payload: dict[str, Any]) -> bool:
        url = self._settings.webhook_url
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    url,
                    content=json.dumps(payload),
                    headers={"Content-Type": "application/json"},
                )
                resp.raise_for_status()
            logger.debug("Webhook notification sent to %s (HTTP %d)", url, resp.status_code)
            return True
        except Exception as exc:
            logger.warning("Webhook notification failed (%s): %s", url, exc)
            return False

    async def _send_telegram(self, message: str) -> bool:
        token = self._settings.telegram_bot_token
        chat_id = self._settings.telegram_chat_id
        url = _TELEGRAM_API.format(token=token)
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    url,
                    json={"chat_id": chat_id, "text": message, "parse_mode": "HTML"},
                )
                resp.raise_for_status()
            logger.debug("Telegram notification sent to chat_id=%s", chat_id)
            return True
        except Exception as exc:
            logger.warning("Telegram notification failed: %s", exc)
            return False


# Module-level singleton
_dispatcher: NotificationDispatcher | None = None


def get_dispatcher() -> NotificationDispatcher:
    """Return the module-level NotificationDispatcher singleton."""
    global _dispatcher
    if _dispatcher is None:
        _dispatcher = NotificationDispatcher()
    return _dispatcher

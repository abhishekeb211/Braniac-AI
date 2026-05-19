import logging
import httpx
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime

from config.settings import get_settings

logger = logging.getLogger("notifier")
class SignalNotifier:
    """
    Handles real-time notifications for research signals.
    """

    @staticmethod
    async def notify_telegram(signal_data: Dict[str, Any]) -> bool:
        """Sends signal alert to a Telegram chat."""
        settings = get_settings()
        if not settings.telegram_bot_token or not settings.telegram_chat_id:
            logger.debug("Telegram credentials not configured.")
            return False

        symbol = signal_data.get("symbol", "UNKNOWN")
        direction = signal_data.get("direction", "NEUTRAL")
        price = signal_data.get("entry_price")
        sl = signal_data.get("stop_loss")
        tp = signal_data.get("target_1")
        reason = signal_data.get("trigger_reason", "No reason provided.")
        confidence = signal_data.get("confidence", 0.0)

        emoji = "🚀" if direction == "BUY" else ("🔻" if direction == "SELL" else "ℹ️")
        
        message = (
            f"{emoji} *NEW SIGNAL: {symbol}* ({direction})\n\n"
            f"📍 *Entry:* {price}\n"
            f"🛑 *Stop Loss:* {sl}\n"
            f"🎯 *Target:* {tp}\n\n"
            f"💪 *Confidence:* {confidence:.2%}\n"
            f"📝 *Reason:* {reason}\n"
        )

        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
        payload = {
            "chat_id": settings.telegram_chat_id,
            "text": message,
            "parse_mode": "Markdown"
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                return True
        except Exception as exc:
            logger.error(f"Telegram notification failed: {exc}")
            return False

    @staticmethod
    async def dispatch_webhook(signal_data: Dict[str, Any], max_retries: int = 3) -> bool:
        """Sends signal JSON to a configured webhook with retry logic."""
        settings = get_settings()
        if not settings.webhook_url:
            return False

        async with httpx.AsyncClient(timeout=10.0) as client:
            for attempt in range(max_retries):
                try:
                    response = await client.post(settings.webhook_url, json=signal_data)
                    response.raise_for_status()
                    return True
                except (httpx.HTTPError, httpx.NetworkError) as exc:
                    wait_time = 2 ** attempt # Exponential backoff
                    logger.warning(f"Webhook attempt {attempt+1} failed: {exc}. Retrying in {wait_time}s...")
                    await asyncio.sleep(wait_time)
            
            logger.error(f"Webhook dispatch failed after {max_retries} attempts.")
            return False

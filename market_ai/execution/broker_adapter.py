"""Live-ready broker adapter boundary.

Concrete broker implementations are intentionally not wired in this phase.
The boundary lets API code fail closed while preserving a stable integration
point for Zerodha, Angel, or another adapter later.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class LiveExecutionUnavailable(RuntimeError):
    """Raised when a live broker route is requested but no adapter is active."""


@dataclass(frozen=True)
class BrokerOrderRequest:
    user_id: int
    symbol: str
    side: str
    quantity: int
    order_type: str
    product_type: str
    validity: str
    price: float | None = None
    trigger_price: float | None = None


@dataclass(frozen=True)
class BrokerOrderResult:
    broker_order_id: str
    status: str
    raw_response: dict


class BrokerAdapter(Protocol):
    name: str

    async def submit_order(self, request: BrokerOrderRequest) -> BrokerOrderResult:
        """Submit an order to a broker and return the broker acknowledgement."""


class DisabledBrokerAdapter:
    name = "disabled"

    async def submit_order(self, request: BrokerOrderRequest) -> BrokerOrderResult:
        raise LiveExecutionUnavailable("No concrete live broker adapter is configured for this build.")


def get_broker_adapter(adapter_name: str | None) -> BrokerAdapter:
    if not adapter_name or adapter_name == "none":
        return DisabledBrokerAdapter()
    return DisabledBrokerAdapter()


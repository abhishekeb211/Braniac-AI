"""TA engine registry.

The registry holds a priority-ordered list of TA engine adapters and resolves
the first available one at call time.  The default order is:

1. ``talib``          — fastest, requires C extension
2. ``pandas_ta``      — community fork, pure Python
3. ``pandas_ta_classic`` — current project default, always present

Callers that need a specific engine can request it by name; the registry
raises ``RuntimeError`` if the named engine is unavailable.

Usage
-----
    from market_ai.ta import get_default_registry

    registry = get_default_registry()
    engine = registry.resolve()           # first available
    engine = registry.resolve("talib")    # explicit, fail-closed
"""

from __future__ import annotations

from typing import Optional

from market_ai.ta.adapters.base import OptionalTAEngineAdapter
from market_ai.ta.adapters.pandas_ta_classic_adapter import PandasTAClassicAdapter
from market_ai.ta.adapters.pandas_ta_adapter import PandasTAAdapter
from market_ai.ta.adapters.talib_adapter import TALibAdapter


class TAEngineRegistry:
    """Priority-ordered registry of TA engine adapters.

    Parameters
    ----------
    adapters : sequence of OptionalTAEngineAdapter
        Ordered highest-priority first.  The registry resolves the first
        adapter whose ``is_available()`` returns ``True``.
    """

    def __init__(self, adapters: list[OptionalTAEngineAdapter]) -> None:
        self._adapters: dict[str, OptionalTAEngineAdapter] = {
            a.engine_name: a for a in adapters
        }
        self._priority: list[str] = [a.engine_name for a in adapters]

    # ── Resolution ────────────────────────────────────────────────────────────

    def resolve(self, engine_name: Optional[str] = None) -> OptionalTAEngineAdapter:
        """Return the adapter to use for indicator computation.

        Parameters
        ----------
        engine_name : str, optional
            If given, return the named adapter (raises if unavailable).
            If omitted, return the first available adapter in priority order.

        Raises
        ------
        RuntimeError
            When the requested engine is not registered or not available.
        ValueError
            When no engine in the registry is available at all.
        """
        if engine_name is not None:
            adapter = self._adapters.get(engine_name)
            if adapter is None:
                registered = ", ".join(self._priority) or "(none)"
                raise RuntimeError(
                    f"TA engine '{engine_name}' is not registered. "
                    f"Registered engines: {registered}"
                )
            adapter.require_available()
            return adapter

        for name in self._priority:
            adapter = self._adapters[name]
            if adapter.is_available():
                return adapter

        raise ValueError(
            "No TA engine adapter is available. "
            "Install at least one of: pandas-ta-classic, pandas-ta, talib."
        )

    # ── Introspection ─────────────────────────────────────────────────────────

    def availability_report(self) -> list[dict]:
        """Return availability info for all registered engines."""
        return [
            {
                "engine": a.engine_name,
                "available": a.is_available(),
                "dependency": a.dependency_name,
                "reason": a.availability().reason,
            }
            for a in (self._adapters[n] for n in self._priority)
        ]


# ── Module-level default registry ─────────────────────────────────────────────

_DEFAULT_REGISTRY: Optional[TAEngineRegistry] = None


def get_default_registry() -> TAEngineRegistry:
    """Return (and lazily initialise) the default TA engine registry.

    Priority: talib > pandas_ta > pandas_ta_classic
    """
    global _DEFAULT_REGISTRY
    if _DEFAULT_REGISTRY is None:
        _DEFAULT_REGISTRY = TAEngineRegistry([
            TALibAdapter(),
            PandasTAAdapter(),
            PandasTAClassicAdapter(),
        ])
    return _DEFAULT_REGISTRY

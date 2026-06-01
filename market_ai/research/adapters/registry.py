"""ML research engine registry.

Priority order: mlfinlab > pycaret.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from market_ai.research.adapters.base import (
    EngineAvailability,
    OptionalResearchEngineAdapter,
    ResearchEngineAdapter,
)
from market_ai.research.adapters.mlfinlab_adapter import MlfinlabAdapter
from market_ai.research.adapters.pycaret_adapter import PyCaretAdapter

_registry_singleton: Optional["ResearchEngineRegistry"] = None


class ResearchEngineRegistry:
    """Priority-ordered registry of ML research engine adapters."""

    def __init__(self, adapters: Sequence[OptionalResearchEngineAdapter]) -> None:
        self._adapters: Dict[str, OptionalResearchEngineAdapter] = {
            a.engine_name: a for a in adapters
        }
        self._priority: List[str] = [a.engine_name for a in adapters]

    def resolve(self, engine_name: Optional[str] = None) -> ResearchEngineAdapter:
        if engine_name is not None:
            if engine_name not in self._adapters:
                raise RuntimeError(
                    f"Unknown research engine '{engine_name}'. "
                    f"Registered: {list(self._adapters.keys())}"
                )
            adapter = self._adapters[engine_name]
            adapter.require_available()
            return adapter  # type: ignore[return-value]

        for name in self._priority:
            adapter = self._adapters[name]
            if adapter.is_available():
                return adapter  # type: ignore[return-value]

        raise ValueError(
            "No ML research engine is available. Install one of: mlfinlab, pycaret."
        )

    def availability_report(self) -> List[EngineAvailability]:
        return [self._adapters[name].availability() for name in self._priority]


def get_default_registry() -> ResearchEngineRegistry:
    """Module-level singleton: mlfinlab > pycaret."""
    global _registry_singleton
    if _registry_singleton is None:
        _registry_singleton = ResearchEngineRegistry(
            [MlfinlabAdapter(), PyCaretAdapter()]
        )
    return _registry_singleton

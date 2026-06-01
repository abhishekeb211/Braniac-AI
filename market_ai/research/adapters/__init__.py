"""market_ai.research.adapters — optional ML research engine adapters."""

from market_ai.research.adapters.base import (
    EngineAvailability,
    OptionalResearchEngineAdapter,
    ResearchEngineAdapter,
    ResearchResult,
)
from market_ai.research.adapters.mlfinlab_adapter import MlfinlabAdapter
from market_ai.research.adapters.pycaret_adapter import PyCaretAdapter
from market_ai.research.adapters.registry import (
    ResearchEngineRegistry,
    get_default_registry,
)

__all__ = [
    "ResearchResult",
    "EngineAvailability",
    "ResearchEngineAdapter",
    "OptionalResearchEngineAdapter",
    "MlfinlabAdapter",
    "PyCaretAdapter",
    "ResearchEngineRegistry",
    "get_default_registry",
]

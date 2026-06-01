"""ML research profile adapter base types.

Defines the ``ResearchEngineAdapter`` protocol and ``OptionalResearchEngineAdapter``
ABC for optional ML research libraries (``mlfinlab``, ``pycaret``).

Interface contract
------------------
Every adapter receives:

- ``features``  – ``pd.DataFrame`` of feature columns (rows = observations).
- ``target``    – ``pd.Series`` of labels/returns aligned to ``features``.
- ``params``    – optional ``dict`` of engine-specific hyperparameters.

And returns a ``ResearchResult`` with standardised experiment metadata.
"""

from __future__ import annotations

import importlib.util
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Protocol, runtime_checkable

import pandas as pd


@dataclass(frozen=True)
class EngineAvailability:
    """Availability report for a research engine adapter."""

    name: str
    available: bool
    dependency: str
    reason: str


@dataclass(frozen=True)
class ResearchResult:
    """Standardised ML research experiment output."""

    engine: str
    best_model_name: str
    score: float
    metric: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class ResearchEngineAdapter(Protocol):
    """Structural protocol for ML research engine adapters."""

    def is_available(self) -> bool: ...

    def availability(self) -> EngineAvailability: ...

    def require_available(self) -> None: ...

    def run_experiment(
        self,
        features: pd.DataFrame,
        target: pd.Series,
        params: Optional[Dict[str, Any]] = None,
    ) -> ResearchResult: ...


class OptionalResearchEngineAdapter(ABC):
    """Base class for optional-dependency ML research adapters."""

    engine_name: str = ""
    dependency_name: str = ""

    def is_available(self) -> bool:
        return importlib.util.find_spec(self.dependency_name) is not None

    def availability(self) -> EngineAvailability:
        available = self.is_available()
        return EngineAvailability(
            name=self.engine_name,
            available=available,
            dependency=self.dependency_name,
            reason="available" if available else f"'{self.dependency_name}' not installed",
        )

    def require_available(self) -> None:
        if not self.is_available():
            raise RuntimeError(
                f"Research engine '{self.engine_name}' is not available: "
                f"'{self.dependency_name}' is not installed."
            )

    @abstractmethod
    def run_experiment(
        self,
        features: pd.DataFrame,
        target: pd.Series,
        params: Optional[Dict[str, Any]] = None,
    ) -> ResearchResult: ...

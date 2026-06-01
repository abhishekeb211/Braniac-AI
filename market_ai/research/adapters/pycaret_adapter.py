"""ML research adapter wrapping ``pycaret`` (optional).

``pycaret`` is a low-code ML experiment automation framework.  This adapter
wraps PyCaret's classification setup/compare_models pipeline and returns the
name and score of the best model found.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd

from market_ai.research.adapters.base import (
    OptionalResearchEngineAdapter,
    ResearchResult,
)


class PyCaretAdapter(OptionalResearchEngineAdapter):
    """Adapter for the ``pycaret`` low-code ML experiment engine."""

    engine_name = "pycaret"
    dependency_name = "pycaret"

    def run_experiment(
        self,
        features: pd.DataFrame,
        target: pd.Series,
        params: Optional[Dict[str, Any]] = None,
    ) -> ResearchResult:
        self.require_available()
        from pycaret.classification import (  # type: ignore
            setup as pc_setup,
            compare_models,
            pull,
        )

        p = params or {}
        n_select = int(p.get("n_select", 3))

        df = features.copy()
        df["__target__"] = target.reindex(df.index)
        df = df.dropna(subset=["__target__"])

        pc_setup(data=df, target="__target__", verbose=False, html=False, session_id=42)
        best = compare_models(n_select=n_select, verbose=False)

        # PyCaret returns a single model or a list; normalise
        if isinstance(best, list):
            best = best[0]

        results_df = pull()
        top_row = results_df.iloc[0]
        score = float(top_row.get("Accuracy", 0.0))
        model_name = type(best).__name__

        return ResearchResult(
            engine=self.engine_name,
            best_model_name=model_name,
            score=score,
            metric="accuracy",
            metadata={"n_select": n_select},
        )

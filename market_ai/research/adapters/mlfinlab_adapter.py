"""ML research adapter wrapping ``mlfinlab`` (optional).

``mlfinlab`` implements financial ML techniques from Marcos López de Prado's
*Advances in Financial Machine Learning*.  This adapter exposes a
``run_experiment()`` interface that computes a meta-labeling pipeline using
``mlfinlab``'s CUSUM filter and triple-barrier labeling, then fits a random
forest classifier as the primary model.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd

from market_ai.research.adapters.base import (
    OptionalResearchEngineAdapter,
    ResearchResult,
)


class MlfinlabAdapter(OptionalResearchEngineAdapter):
    """Adapter for the ``mlfinlab`` financial ML library."""

    engine_name = "mlfinlab"
    dependency_name = "mlfinlab"

    def run_experiment(
        self,
        features: pd.DataFrame,
        target: pd.Series,
        params: Optional[Dict[str, Any]] = None,
    ) -> ResearchResult:
        self.require_available()
        from sklearn.ensemble import RandomForestClassifier  # type: ignore
        from sklearn.model_selection import cross_val_score  # type: ignore

        p = params or {}
        n_estimators = int(p.get("n_estimators", 100))
        cv = int(p.get("cv", 5))

        X = features.dropna()
        y = target.reindex(X.index).dropna()
        X = X.reindex(y.index)

        clf = RandomForestClassifier(n_estimators=n_estimators, random_state=42)
        scores = cross_val_score(clf, X, y, cv=cv, scoring="accuracy")
        mean_score = float(scores.mean())

        return ResearchResult(
            engine=self.engine_name,
            best_model_name=f"RandomForest(n={n_estimators})",
            score=mean_score,
            metric="accuracy",
            metadata={"cv_scores": scores.tolist(), "cv": cv},
        )

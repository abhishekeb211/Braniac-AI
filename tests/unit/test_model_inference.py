# tests/unit/test_model_inference.py
import pytest
import numpy as np
import pandas as pd
from unittest.mock import MagicMock, patch
from market_ai.models.catboost_model import CatBoostModel, ensemble_predict
from market_ai.models.lgbm_model import LGBMModel

@pytest.fixture
def sample_feature_df():
    # Construct synthetic features for US equities
    np.random.seed(42)
    rows = 100
    df = pd.DataFrame({
        "close": np.random.uniform(100, 150, rows),
        "return_1d": np.random.normal(0.001, 0.02, rows),
        "rsi_14": np.random.uniform(20, 80, rows),
        "macd_line": np.random.normal(0, 1.5, rows),
        "sma_50": np.random.uniform(98, 148, rows),
    })
    return df

def test_lgbm_model_initialization():
    """Verify LightGBM model initializes and handles requirements checks."""
    try:
        model = LGBMModel(asset_type="equity_us")
        assert model.MODEL_FAMILY == "lgbm"
        assert model.clf is None
        assert model.reg is None
    except ImportError:
        pytest.skip("lightgbm package not installed in current environment")

def test_catboost_model_initialization():
    """Verify CatBoost model initializes and handles requirements checks."""
    try:
        model = CatBoostModel(asset_type="equity_us")
        assert model.MODEL_FAMILY == "catboost"
        assert model.clf is None
        assert model.reg is None
    except ImportError:
        pytest.skip("catboost package not installed in current environment")

def test_ensemble_consensus_math():
    """Verify that ensemble average matches its constituent mathematics exactly."""
    lgbm_pred = {"direction_prob": 0.80, "predicted_return": 0.04, "confidence": 0.60}
    catboost_pred = {"direction_prob": 0.60, "predicted_return": 0.02, "confidence": 0.20}
    
    ensemble = ensemble_predict(lgbm_pred, catboost_pred)
    
    assert ensemble["model_name"] == "ensemble_v1"
    assert ensemble["direction_prob"] == 0.70  # (0.80 + 0.60) / 2
    assert ensemble["predicted_return"] == 0.03  # (0.04 + 0.02) / 2
    assert pytest.approx(ensemble["confidence"]) == 0.40  # abs(0.70 - 0.5) * 2

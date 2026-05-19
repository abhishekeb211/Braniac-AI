# tests/unit/test_new_models.py
"""
Unit tests for newly added model families:
XGBoost, Random Forest, TFT, and Stacking Meta-Learner.
"""

import pytest
import numpy as np
import pandas as pd
from unittest.mock import MagicMock, patch


# ── XGBoost ──────────────────────────────────────────────────────────────────

def test_xgboost_model_initialization():
    """Verify XGBoost model initializes with correct interface."""
    try:
        from market_ai.models.xgboost_model import XGBoostModel
        model = XGBoostModel(asset_type="equity_us")
        assert model.MODEL_FAMILY == "xgboost"
        assert model.clf is None
        assert model.reg is None
        assert model.asset_type == "equity_us"
    except ImportError:
        pytest.skip("xgboost package not installed")


def test_xgboost_model_different_asset_types():
    """Verify XGBoost model initializes for various asset types."""
    try:
        from market_ai.models.xgboost_model import XGBoostModel
        for atype in ["equity_us", "equity_india", "crypto"]:
            model = XGBoostModel(asset_type=atype)
            assert model.asset_type == atype
    except ImportError:
        pytest.skip("xgboost package not installed")


# ── Random Forest ────────────────────────────────────────────────────────────

def test_random_forest_model_initialization():
    """Verify Random Forest model initializes with correct interface."""
    from market_ai.models.random_forest_model import RandomForestModel
    model = RandomForestModel(asset_type="equity_us")
    assert model.MODEL_FAMILY == "random_forest"
    assert model.clf is None
    assert model.reg is None


def test_random_forest_model_predict_raises_before_train():
    """Verify predict raises RuntimeError if model is not trained."""
    from market_ai.models.random_forest_model import RandomForestModel
    model = RandomForestModel(asset_type="crypto")
    df = pd.DataFrame({"col1": [1.0]})
    with pytest.raises(RuntimeError, match="not trained"):
        model.predict(df)


# ── TFT ──────────────────────────────────────────────────────────────────────

def test_tft_model_initialization():
    """Verify TFT model initializes with correct interface."""
    try:
        from market_ai.models.tft_model import TFTModel
        model = TFTModel(asset_type="equity_us", sequence_length=30)
        assert model.MODEL_FAMILY == "tft"
        assert model.seq_len == 30
        assert model.net is None
    except (ImportError, OSError):
        pytest.skip("PyTorch not available in current environment")


def test_tft_model_predict_raises_before_train():
    """Verify TFT predict raises RuntimeError before training."""
    try:
        from market_ai.models.tft_model import TFTModel
        model = TFTModel(asset_type="equity_us")
        df = pd.DataFrame({"col1": [1.0] * 60})
        with pytest.raises(RuntimeError, match="not trained"):
            model.predict(df)
    except (ImportError, OSError):
        pytest.skip("PyTorch not available in current environment")


# ── Stacking Meta-Learner ────────────────────────────────────────────────────

def test_stacking_ensemble_initialization():
    """Verify Stacking ensemble initializes with correct interface."""
    from market_ai.models.stacking_model import StackingEnsemble
    model = StackingEnsemble(asset_type="equity_us")
    assert model.MODEL_FAMILY == "stacking_v2"
    assert model.meta_clf is None
    assert model.meta_reg is None


def test_stacking_predict_raises_before_train():
    """Verify predict raises RuntimeError if meta-learner is not trained."""
    from market_ai.models.stacking_model import StackingEnsemble
    model = StackingEnsemble()
    with pytest.raises(RuntimeError, match="not trained"):
        model.predict({"lgbm": 0.7, "catboost": 0.6})


# ── Multi-Model Ensemble Predict ─────────────────────────────────────────────

def test_multi_model_ensemble_predict_basic():
    """Verify multi-model ensemble averaging matches expected math."""
    from market_ai.models.stacking_model import multi_model_ensemble_predict
    preds = [
        {"direction_prob": 0.80, "predicted_return": 0.04, "confidence": 0.60},
        {"direction_prob": 0.60, "predicted_return": 0.02, "confidence": 0.20},
        {"direction_prob": 0.70, "predicted_return": 0.03, "confidence": 0.40},
    ]
    result = multi_model_ensemble_predict(*preds)
    assert result["model_name"] == "ensemble_v1"
    assert result["n_models"] == 3
    assert pytest.approx(result["direction_prob"], abs=1e-6) == 0.70  # (0.80+0.60+0.70)/3
    assert pytest.approx(result["predicted_return"], abs=1e-6) == 0.03  # (0.04+0.02+0.03)/3
    assert pytest.approx(result["confidence"], abs=1e-6) == 0.40  # abs(0.70-0.5)*2


def test_multi_model_ensemble_predict_single():
    """Verify ensemble works with single model."""
    from market_ai.models.stacking_model import multi_model_ensemble_predict
    result = multi_model_ensemble_predict({"direction_prob": 0.65, "predicted_return": 0.01})
    assert result["n_models"] == 1
    assert result["direction_prob"] == 0.65


def test_multi_model_ensemble_predict_empty():
    """Verify ensemble handles zero models gracefully."""
    from market_ai.models.stacking_model import multi_model_ensemble_predict
    result = multi_model_ensemble_predict()
    assert result["direction_prob"] == 0.5
    assert result["predicted_return"] is None


def test_multi_model_ensemble_four_models():
    """Verify ensemble works with 4 models (the new full lineup)."""
    from market_ai.models.stacking_model import multi_model_ensemble_predict
    preds = [
        {"direction_prob": 0.80, "predicted_return": 0.04},  # LGBM
        {"direction_prob": 0.60, "predicted_return": 0.02},  # CatBoost
        {"direction_prob": 0.75, "predicted_return": 0.03},  # XGBoost
        {"direction_prob": 0.55, "predicted_return": 0.01},  # Random Forest
    ]
    result = multi_model_ensemble_predict(*preds)
    assert result["n_models"] == 4
    expected_prob = (0.80 + 0.60 + 0.75 + 0.55) / 4
    expected_ret = (0.04 + 0.02 + 0.03 + 0.01) / 4
    assert pytest.approx(result["direction_prob"], abs=1e-6) == expected_prob
    assert pytest.approx(result["predicted_return"], abs=1e-6) == expected_ret


# ── Backward Compatibility ───────────────────────────────────────────────────

def test_old_ensemble_predict_still_works():
    """Verify the original 2-model ensemble_predict in catboost_model.py still works."""
    try:
        from market_ai.models.catboost_model import ensemble_predict
    except (ImportError, RuntimeWarning, Exception):
        pytest.skip("catboost not available in current environment")
        return
    lgbm_pred = {"direction_prob": 0.80, "predicted_return": 0.04, "confidence": 0.60}
    catboost_pred = {"direction_prob": 0.60, "predicted_return": 0.02, "confidence": 0.20}
    result = ensemble_predict(lgbm_pred, catboost_pred)
    assert result["model_name"] == "ensemble_v1"
    assert result["direction_prob"] == 0.70
    assert result["predicted_return"] == 0.03


# ── ANN Model ────────────────────────────────────────────────────────────────

def test_ann_model_initialization():
    """Verify ANN model initializes with correct interface."""
    try:
        from market_ai.models.ann_model import ANNModel
        model = ANNModel(asset_type="equity_us")
        assert model.MODEL_FAMILY == "ann"
        assert model.net is None
    except (ImportError, OSError):
        pytest.skip("PyTorch not available")


def test_ann_model_predict_raises_before_train():
    try:
        from market_ai.models.ann_model import ANNModel
        model = ANNModel(asset_type="equity_us")
        df = pd.DataFrame({"col1": [1.0]})
        with pytest.raises(RuntimeError, match="not trained"):
            model.predict(df)
    except (ImportError, OSError):
        pytest.skip("PyTorch not available")


# ── CNN Model ────────────────────────────────────────────────────────────────

def test_cnn_model_initialization():
    """Verify CNN model initializes with correct interface."""
    try:
        from market_ai.models.cnn_model import CNNModel
        model = CNNModel(asset_type="equity_us", sequence_length=20)
        assert model.MODEL_FAMILY == "cnn"
        assert model.seq_len == 20
        assert model.net is None
    except (ImportError, OSError):
        pytest.skip("PyTorch not available")


def test_cnn_model_predict_raises_before_train():
    try:
        from market_ai.models.cnn_model import CNNModel
        model = CNNModel(asset_type="equity_us")
        df = pd.DataFrame({"col1": [1.0] * 30})
        with pytest.raises(RuntimeError, match="not trained"):
            model.predict(df)
    except (ImportError, OSError):
        pytest.skip("PyTorch not available")


# ── CNN-LSTM Model ───────────────────────────────────────────────────────────

def test_cnn_lstm_model_initialization():
    """Verify CNN-LSTM model initializes with correct interface."""
    try:
        from market_ai.models.cnn_lstm_model import CNNLSTMModel
        model = CNNLSTMModel(asset_type="crypto", sequence_length=30)
        assert model.MODEL_FAMILY == "cnn_lstm"
        assert model.seq_len == 30
        assert model.net is None
    except (ImportError, OSError):
        pytest.skip("PyTorch not available")


# ── LSTM Model ───────────────────────────────────────────────────────────────

def test_lstm_model_initialization():
    """Verify LSTM model initializes with correct interface."""
    try:
        from market_ai.models.lstm_model import LSTMModel
        model = LSTMModel(asset_type="equity_india", hidden_dim=64)
        assert model.MODEL_FAMILY == "lstm"
        assert model.hidden_dim == 64
        assert model.net is None
    except (ImportError, OSError):
        pytest.skip("PyTorch not available")


def test_lstm_model_predict_raises_before_train():
    try:
        from market_ai.models.lstm_model import LSTMModel
        model = LSTMModel(asset_type="equity_us")
        df = pd.DataFrame({"col1": [1.0] * 30})
        with pytest.raises(RuntimeError, match="not trained"):
            model.predict(df)
    except (ImportError, OSError):
        pytest.skip("PyTorch not available")


# ── Transformer Model ───────────────────────────────────────────────────────

def test_transformer_model_initialization():
    """Verify Transformer model initializes with correct interface."""
    try:
        from market_ai.models.transformer_model import TransformerModel
        model = TransformerModel(asset_type="equity_us", d_model=64, n_heads=4, n_layers=2)
        assert model.MODEL_FAMILY == "transformer"
        assert model.d_model == 64
        assert model.n_heads == 4
        assert model.n_layers == 2
        assert model.net is None
    except (ImportError, OSError):
        pytest.skip("PyTorch not available")


def test_transformer_model_predict_raises_before_train():
    try:
        from market_ai.models.transformer_model import TransformerModel
        model = TransformerModel(asset_type="equity_us")
        df = pd.DataFrame({"col1": [1.0] * 60})
        with pytest.raises(RuntimeError, match="not trained"):
            model.predict(df)
    except (ImportError, OSError):
        pytest.skip("PyTorch not available")


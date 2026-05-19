"""
Unit tests for DecisionAgent in market_ai/agents/decision_agent.py.
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone

from market_ai.agents.decision_agent import DecisionAgent

@pytest.fixture
def mock_db():
    db = MagicMock()
    db.execute = AsyncMock(return_value=MagicMock())
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    db.refresh = AsyncMock()
    db.add = MagicMock()
    db.add_all = MagicMock()
    return db

@pytest.fixture
def agent(mock_db):
    return DecisionAgent(mock_db)

@pytest.mark.asyncio
class TestDecisionAgent:
    
    @patch("market_ai.agents.decision_agent.resolve_to_record")
    @patch("market_ai.agents.decision_agent.FeatureBuilder")
    async def test_run_success_flow(self, mock_builder_cls, mock_resolve, agent, mock_db):
        """Verify the full success path of the DecisionAgent."""
        # 1. Setup mocks
        mock_resolve.return_value = {
            "internal_symbol": "US_EQ_AAPL",
            "display_symbol": "AAPL",
            "asset_type": "equity_us",
        }
        
        # Mock FeatureBuilder and load_wide
        mock_builder = mock_builder_cls.return_value
        import pandas as pd
        mock_builder.load_wide = AsyncMock(return_value=pd.DataFrame([{"close": 150.0, "rsi_14": 45.0, "return_1d": 0.01}]))
        
        # Mock Asset and Prediction retrieval
        mock_asset = MagicMock()
        mock_asset.id = 1
        mock_asset.internal_symbol = "US_EQ_AAPL"
        
        mock_pred = MagicMock()
        mock_pred.model_name = "ensemble_v1"
        mock_pred.prediction_date = datetime.now()
        mock_pred.direction_prob = 0.65
        mock_pred.predicted_return = 0.01
        mock_pred.confidence = 0.3
        mock_pred.signal = "BUY"
        
        # Setup DB execution mocks
        mock_asset_res = MagicMock()
        mock_asset_res.scalar_one_or_none.return_value = mock_asset

        mock_bar_res = MagicMock()
        mock_bar_res.scalar_one_or_none.return_value = datetime.now()

        mock_model_res = MagicMock()
        mock_model_res.scalar_one_or_none.return_value = None

        mock_db.execute.side_effect = [
            mock_asset_res,   # select(Asset)
            mock_model_res,   # _saved_decision: Asset.asset_type
            mock_model_res,   # _saved_decision: Prediction
            mock_model_res,   # _saved_decision: Signal
            mock_model_res,   # _saved_decision 2: Asset.asset_type
            mock_model_res,   # _saved_decision 2: Prediction
            mock_model_res,   # _saved_decision 2: Signal
            mock_bar_res,     # select(OhlcvBar.time)
            mock_model_res,   # select(ModelRegistry) for LGBM
            mock_model_res,   # select(ModelRegistry) for CatBoost
        ]
        
        # 2. Run agent
        from market_ai.agents.decision_agent import settings
        settings.enable_live_trading = True
        agent._predict = AsyncMock(return_value={
            "direction_prob": 0.65,
            "confidence": 0.3,
            "predicted_return": 0.01,
        })
        result = await agent.run("AAPL")
        
        # 3. Assertions
        assert result["symbol"] == "US_EQ_AAPL"
        assert result["signal"] == "BUY"
        assert result["action_class"] in ("PASS", "WARN", "REJECT")
        assert "sentiment" in result
        assert "timestamp" in result

    @patch("market_ai.agents.decision_agent.resolve_to_record")
    async def test_run_invalid_symbol_returns_error(self, mock_resolve, agent):
        from market_ai.data.assets.asset_resolver import AssetNotFoundError
        mock_resolve.side_effect = AssetNotFoundError("Symbol not found")
        
        result = await agent.run("INVALID")
        assert "error" in result
        assert "not found" in result["error"].lower()

    @patch("market_ai.agents.decision_agent.resolve_to_record")
    @patch("market_ai.agents.decision_agent.FeatureBuilder")
    async def test_run_no_features_returns_error(self, mock_builder_cls, mock_resolve, agent):
        mock_resolve.return_value = {"internal_symbol": "US_EQ_AAPL", "asset_type": "equity_us"}
        mock_builder = mock_builder_cls.return_value
        import pandas as pd
        mock_builder.load_wide = AsyncMock(return_value=pd.DataFrame()) # Empty
        
        result = await agent.run("AAPL")
        assert "error" in result
        assert "insufficient feature" in result["error"].lower()

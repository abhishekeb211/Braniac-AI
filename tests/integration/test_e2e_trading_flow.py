import pytest
import pandas as pd
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone
import os

from httpx import AsyncClient, ASGITransport
from market_ai.db.models import Asset, OhlcvBar, User


@pytest.fixture
def mock_asset_and_bars():
    asset = Asset(
        id=101,
        internal_symbol="US_EQ_AAPL",
        display_symbol="AAPL",
        asset_type="equity",
        active=True
    )
    
    # 5 bars of sample data
    bars = [
        OhlcvBar(asset_id=101, time=datetime(2026, 5, 1, tzinfo=timezone.utc), open=150.0, high=155.0, low=149.0, close=154.0, volume=10000.0, source="yfinance"),
        OhlcvBar(asset_id=101, time=datetime(2026, 5, 2, tzinfo=timezone.utc), open=154.0, high=158.0, low=153.0, close=157.0, volume=12000.0, source="yfinance"),
        OhlcvBar(asset_id=101, time=datetime(2026, 5, 3, tzinfo=timezone.utc), open=157.0, high=159.0, low=155.0, close=156.0, volume=11000.0, source="yfinance"),
        OhlcvBar(asset_id=101, time=datetime(2026, 5, 4, tzinfo=timezone.utc), open=156.0, high=162.0, low=155.0, close=161.0, volume=15000.0, source="yfinance"),
        OhlcvBar(asset_id=101, time=datetime(2026, 5, 5, tzinfo=timezone.utc), open=161.0, high=165.0, low=160.0, close=164.0, volume=18000.0, source="yfinance"),
    ]
    return asset, bars


@pytest.mark.anyio
@patch("market_ai.features.feature_builder.FeatureBuilder.load_wide")
@patch("market_ai.agents.decision_agent.DecisionAgent._predict")
@patch("market_ai.sentiment.finbert.get_analyser")
@patch("market_ai.data.sources.rate_limit_manager.RateLimitManager.wait_if_needed")
@patch("market_ai.agents.orchestrator.resolve_to_record")
@patch("services.api.routers.reports.boto3.client")
async def test_full_e2e_data_to_report_flow(
    mock_s3_client,
    mock_resolve,
    mock_wait_if_needed,
    mock_get_analyser,
    mock_predict,
    mock_load_wide,
    mock_asset_and_bars,
):
    # Setup mocks
    asset, bars = mock_asset_and_bars
    mock_resolve.return_value = {
        "internal_symbol": "US_EQ_AAPL",
        "display_symbol": "AAPL",
        "asset_type": "equity",
        "source": "yfinance"
    }
    
    # Return a mocked wide DataFrame with return_1d column
    sample_df = pd.DataFrame(
        [{"return_1d": 0.02, "close": 164.0}],
        index=pd.to_datetime([datetime(2026, 5, 5, tzinfo=timezone.utc)])
    )
    mock_load_wide.return_value = sample_df
    
    # Return predefined mock ML predictions
    mock_predict.return_value = {
        "direction_prob": 0.65,
        "confidence": 0.85,
        "predicted_return": 0.05
    }
    
    # Return mock FinBERT analyser
    mock_analyser = MagicMock()
    mock_analyser.analyse_for_asset = AsyncMock(return_value={
        "sentiment": "bullish",
        "positive": 0.8,
        "negative": 0.1,
        "neutral": 0.1
    })
    mock_get_analyser.return_value = mock_analyser
    
    # Clean up old debug file
    debug_path = r"d:\Stock Market\scratch\debug_execute.txt"
    os.makedirs(os.path.dirname(debug_path), exist_ok=True)
    if os.path.exists(debug_path):
        os.remove(debug_path)
    
    # Mock database queries for lookup and health checks
    mock_db = MagicMock()
    mock_db.add = MagicMock()
    mock_db.commit = AsyncMock()
    mock_db.refresh = AsyncMock()
    
    async def mock_execute(stmt, *args, **kwargs):
        sql_str = str(stmt).lower()
        mock_res = MagicMock()
        
        with open(debug_path, "a") as f:
            f.write(f"SQL: {sql_str}\n")
            
        if "count(" in sql_str:
            with open(debug_path, "a") as f:
                f.write("-> Match: count (returns 10)\n")
            mock_res.scalar.return_value = 10
            mock_res.scalar_one_or_none.return_value = 10
            return mock_res
        elif "from data_quality_checks" in sql_str:
            with open(debug_path, "a") as f:
                f.write("-> Match: data_quality_checks table\n")
            dq = MagicMock()
            dq.status = "clean"
            dq.issues = []
            dq.checked_at = datetime(2026, 5, 5, tzinfo=timezone.utc)
            mock_res.scalar_one_or_none.return_value = dq
            return mock_res
        elif "from assets" in sql_str:
            with open(debug_path, "a") as f:
                f.write("-> Match: assets table\n")
            mock_res.scalar_one_or_none.return_value = asset
            mock_res.scalars.return_value.all.return_value = [asset]
            return mock_res
        elif "from ohlcv_bars" in sql_str:
            with open(debug_path, "a") as f:
                f.write("-> Match: ohlcv_bars table\n")
            mock_res.scalar_one_or_none.return_value = datetime(2026, 5, 5, tzinfo=timezone.utc)
            mock_res.scalar.return_value = datetime(2026, 5, 5, tzinfo=timezone.utc)
            mock_res.scalars.return_value.all.return_value = bars
            return mock_res
        else:
            with open(debug_path, "a") as f:
                f.write("-> Match: fallback\n")
            mock_res.scalar_one_or_none.return_value = None
            mock_res.scalar.return_value = None
            mock_res.scalars.return_value.all.return_value = []
            return mock_res

    mock_db.execute = mock_execute
    
    # Mock S3 Client
    mock_s3 = MagicMock()
    mock_s3_client.return_value = mock_s3

    # Setup FastAPI dependency overrides
    from services.api.main import app
    from market_ai.db.session import get_db
    from market_ai.security.auth import get_current_user

    async def _override_get_current_user():
        return User(id=1, username="test_admin", role="admin")

    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[get_current_user] = _override_get_current_user

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        # Step 1: Run decision endpoint E2E
        decision_resp = await ac.post(
            "/api/v1/reasoning/decision",
            json={"symbol": "AAPL", "model_name": "ensemble_v1"}
        )
        assert decision_resp.status_code == 200, f"Error: {decision_resp.text}"
        decision_data = decision_resp.json()
        assert decision_data["symbol"] == "US_EQ_AAPL"
        assert "signal" in decision_data
        assert "risk_flags" in decision_data

        # Step 2: Trigger daily report compilation
        report_resp = await ac.post("/api/v1/reports/daily/generate")
        assert report_resp.status_code == 202
        report_data = report_resp.json()
        assert report_data["status"] == "success"
        assert "report_id" in report_data

        # Step 3: Run system deep health checks
        health_resp = await ac.get("/api/v1/system/health/deep")
        assert health_resp.status_code == 200
        health_data = health_resp.json()
        assert health_data["status"] in ("healthy", "degraded")

    # Reset overrides
    app.dependency_overrides.clear()

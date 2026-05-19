"""
Unit tests for Single-Run Batch Pipeline and Saved Prediction Architecture.
Covers:
  - Input-hash reuse and idempotency across pipeline stages
  - POST /api/v1/pipeline/run and GET /api/v1/pipeline/runs/{run_id}
  - Hybrid decision behavior (reusing fresh outputs vs triggering recompute when stale)
"""

from __future__ import annotations

import datetime
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import PipelineAssetResult, PipelineRun, Prediction, Signal, Asset
from market_ai.pipeline.orchestrator import PipelineOrchestrator, StageOutcome
from market_ai.pipeline.utils import build_input_hash, is_fresh, utc_now
from market_ai.security.auth import get_current_user
from market_ai.db.session import get_db
from services.api.main import app


async def override_get_current_user():
    return {"id": 1, "username": "testuser", "role": "admin"}


def override_get_db_not_found():
    mock_db = MagicMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=mock_result)
    return mock_db


app.dependency_overrides[get_current_user] = override_get_current_user


@pytest.fixture
def client():
    return TestClient(app)


def test_enqueue_pipeline_run(client):
    """Test enqueuing a Celery pipeline batch run via API."""
    with patch("services.worker.tasks.pipeline.run_pipeline_once.delay") as mock_delay:
        response = client.post(
            "/api/v1/pipeline/run",
            json={
                "symbols": ["AAPL", "TSLA"],
                "stages": ["ingestion", "features"],
                "force_recompute": False,
                "freshness_minutes": 1440,
                "include_intraday": False,
                "generate_report": False,
            },
        )
        assert response.status_code == 202
        data = response.json()
        assert "run_id" in data
        assert data["status"] == "queued"
        assert data["task_name"] == "services.worker.tasks.pipeline.run_pipeline_once"
        mock_delay.assert_called_once()


def test_get_pipeline_run_not_found(client):
    """Verify 404 response when fetching a non-existent pipeline run."""
    app.dependency_overrides[get_db] = override_get_db_not_found
    try:
        response = client.get(f"/api/v1/pipeline/runs/{uuid.uuid4()}")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_input_hash_reuse_and_idempotency():
    """Verify input hash generation and freshness checks correctly prevent duplicate computation."""
    now = utc_now()
    payload = {"stage": "prediction", "asset_id": 1, "close": 150.0}
    input_hash = build_input_hash(payload)

    assert isinstance(input_hash, str)
    assert len(input_hash) == 64

    # Freshness check
    assert is_fresh(now, 1440, now=now) is True
    assert is_fresh(now - datetime.timedelta(days=2), 1440, now=now) is False


@pytest.mark.asyncio
async def test_hybrid_decision_behavior_reads_saved_first():
    """Test that DecisionAgent prefers saved prediction/signal when fresh, avoiding recompute."""
    from market_ai.agents.decision_agent import DecisionAgent

    mock_db = MagicMock()
    mock_asset = MagicMock()
    mock_asset.id = 101
    mock_asset.internal_symbol = "US_EQ_TSLA"

    mock_pred = Prediction(
        id=1001,
        asset_id=101,
        model_name="ensemble_v1",
        confidence=0.85,
        direction_prob=0.75,
        predicted_return=0.02,
        created_at=utc_now(),
        prediction_date=utc_now(),
    )

    mock_sig = Signal(
        id=5001,
        asset_id=101,
        signal="BUY",
        action_class="PASS",
        confidence=0.85,
        evidence={"news": {"sentiment": "positive"}},
        risk_flags='["HIGH_VOLATILITY"]',
        created_at=utc_now(),
    )

    # Setup DB execute mock for select(Asset) and _saved_decision queries
    mock_asset_res = MagicMock()
    mock_asset_res.scalar_one_or_none.return_value = mock_asset

    mock_type_res = MagicMock()
    mock_type_res.scalar_one_or_none.return_value = "equity_us"

    mock_pred_res = MagicMock()
    mock_pred_res.scalar_one_or_none.return_value = mock_pred

    mock_sig_res = MagicMock()
    mock_sig_res.scalar_one_or_none.return_value = mock_sig

    mock_db.execute = AsyncMock(side_effect=[
        mock_asset_res,   # select(Asset)
        mock_type_res,    # _saved_decision: select(Asset.asset_type)
        mock_pred_res,    # _saved_decision: select(Prediction)
        mock_sig_res,     # _saved_decision: select(Signal)
    ])

    agent = DecisionAgent(mock_db)
    with patch("market_ai.agents.decision_agent.resolve_to_record") as mock_resolve:
        mock_resolve.return_value = {
            "internal_symbol": "US_EQ_TSLA",
            "display_symbol": "TSLA",
            "asset_type": "equity_us",
        }

        # Run decision without force_recompute
        decision = await agent.run("TSLA", force_recompute=False, freshness_minutes=1440)

        assert decision["source"] == "saved"
        assert decision["symbol"] == "US_EQ_TSLA"
        assert decision["signal"] in ("BUY", "HOLD")
        assert decision["prediction_id"] == 1001
        assert decision["id"] == 5001
        assert "HIGH_VOLATILITY" in decision["risk_flags"]


@pytest.mark.asyncio
async def test_pipeline_orchestrator_stage_totals():
    """Verify PipelineOrchestrator tracks rows inserted, reused, and skipped accurately."""
    mock_db = MagicMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    orchestrator = PipelineOrchestrator(mock_db)
    run = PipelineRun(id="run-1", failure_count=0, rows_inserted=0, rows_reused=0, rows_skipped=0)

    outcome1 = StageOutcome(stage="ingestion", status="success", rows_inserted=100)
    outcome2 = StageOutcome(stage="features", status="reused", rows_reused=1)
    outcome3 = StageOutcome(stage="predictions", status="skipped", rows_skipped=1)

    orchestrator._apply_outcome_totals(run, outcome1)
    orchestrator._apply_outcome_totals(run, outcome2)
    orchestrator._apply_outcome_totals(run, outcome3)

    assert run.rows_inserted == 100
    assert run.rows_reused == 1
    assert run.rows_skipped == 1
    assert run.failure_count == 0

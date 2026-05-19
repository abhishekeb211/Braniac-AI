import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone
from market_ai.reporting.generator import ReportGenerator
from services.api.routers.reports import list_reports, get_report_metadata
from market_ai.db.models import Report, User

@pytest.mark.asyncio
async def test_report_generator_aggregation():
    db = MagicMock()
    db.execute = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    db.add = MagicMock()
    
    # Mock database queries for assets, candles, setups, news, signals, drift
    mock_execute_result = MagicMock()
    mock_execute_result.scalar.side_effect = [15, datetime.now(timezone.utc), 0, 0, "Unknown"]
    
    mock_scalars = MagicMock()
    mock_scalars.all.return_value = []
    mock_execute_result.scalars.return_value = mock_scalars
    
    mock_execute_result.scalar_one_or_none.return_value = None
    db.execute.return_value = mock_execute_result
    
    generator = ReportGenerator(db)
    
    # Patch boto3 client to avoid actual network requests during unit tests
    with patch("boto3.client") as mock_boto:
        mock_s3 = MagicMock()
        mock_boto.return_value = mock_s3
        
        # Call generate daily report
        res = await generator.generate_daily_report()
        
        assert "report_id" in res
        assert "minio_key" in res
        assert "data" in res
        assert res["status"] == "completed"
        
        # Check components of report payload
        data = res["data"]
        assert "summary" in data
        assert "technical_snapshot" in data
        assert "fundamental_news" in data
        assert "model_operational_status" in data


@pytest.mark.asyncio
async def test_list_reports():
    db = MagicMock()
    db.execute = AsyncMock()
    
    # Mocking returns of Report row
    report_row = Report(
        id=42,
        report_date=datetime.now(timezone.utc),
        report_type="daily",
        minio_key="reports/daily_intel_2026-05-06.json",
        status="completed",
        report_metadata={"total_monitored_assets": 5}
    )
    
    mock_scalars = MagicMock()
    mock_scalars.all.return_value = [report_row]
    mock_execute_result = MagicMock()
    mock_execute_result.scalars.return_value = mock_scalars
    db.execute.return_value = mock_execute_result

    res = await list_reports(report_type=None, db=db)
    assert len(res) == 1
    assert res[0]["id"] == 42
    assert res[0]["report_type"] == "daily"
    assert res[0]["summary_metadata"]["total_monitored_assets"] == 5


@pytest.mark.asyncio
async def test_get_report_metadata():
    db = MagicMock()
    db.execute = AsyncMock()
    
    report_row = Report(
        id=10,
        report_date=datetime.now(timezone.utc),
        report_type="daily",
        minio_key="reports/daily_intel_2026-05-06.json",
        status="completed",
        report_metadata={"total_monitored_assets": 10}
    )
    
    mock_execute_result = MagicMock()
    mock_execute_result.scalar_one_or_none.return_value = report_row
    db.execute.return_value = mock_execute_result

    res = await get_report_metadata(report_id=10, db=db)
    assert res["id"] == 10
    assert res["summary_metadata"]["total_monitored_assets"] == 10

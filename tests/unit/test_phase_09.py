import pytest
from unittest import mock
from datetime import date
from market_ai.data.actions.eod_ingestion import trigger_eod_ingestion

@pytest.mark.asyncio
async def test_trigger_eod_ingestion_skipped_holiday():
    """Verify that trigger_eod_ingestion skips execution gracefully on non-trading days."""
    with mock.patch("market_ai.data.actions.eod_ingestion.is_trading_day", return_value=False):
        res = await trigger_eod_ingestion("us")
        assert res["status"] == "skipped"
        assert res["market"] == "us"
        assert res["reason"] == "Non-trading day"
        assert res["rows_fetched"] == 0

@pytest.mark.asyncio
async def test_trigger_eod_ingestion_unsupported_market():
    """Verify trigger_eod_ingestion raises ValueError for invalid market descriptors."""
    with pytest.raises(ValueError) as exc:
        await trigger_eod_ingestion("europe")
    assert "Unsupported market" in str(exc.value)

@pytest.mark.asyncio
async def test_trigger_eod_ingestion_success_us():
    """Verify successful ingestion execution path returns status success and correct keys."""
    with mock.patch("market_ai.data.actions.eod_ingestion.is_trading_day", return_value=True), \
         mock.patch("services.worker.tasks.ingest_us_equities._ingest_us_batch", new_callable=mock.AsyncMock) as mock_batch:
         
        res = await trigger_eod_ingestion("us")
        assert res["status"] == "success"
        assert res["market"] == "us"
        assert res["rows_fetched"] == 1
        assert res["rows_inserted"] == 1
        mock_batch.assert_called_once()

@pytest.mark.asyncio
async def test_trigger_eod_ingestion_failure():
    """Verify failure state triggers error logging and handles timeouts gracefully."""
    with mock.patch("market_ai.data.actions.eod_ingestion.is_trading_day", return_value=True), \
         mock.patch("services.worker.tasks.ingest_us_equities._ingest_us_batch", side_effect=Exception("Timeout Connection")):
         
        res = await trigger_eod_ingestion("us")
        assert res["status"] == "failed"
        assert res["market"] == "us"
        assert "Timeout Connection" in res["error"]
        assert res["rows_fetched"] == 0

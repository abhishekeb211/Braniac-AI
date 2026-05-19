import pytest
from unittest import mock
from services.api.routers.scanners import run_scan, ScanRequest

@pytest.mark.asyncio
async def test_run_scan_success():
    """Verify that run_scan calls scan_assets and returns symbols."""
    mock_symbols = ["AAPL", "MSFT"]
    
    with mock.patch("services.api.routers.scanners.scan_assets", return_value=mock_symbols):
        payload = ScanRequest(min_volume=1000.0)
        response = await run_scan(payload=payload)
        
        assert response.symbols == mock_symbols

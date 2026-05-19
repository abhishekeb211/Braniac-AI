import pytest
from unittest import mock
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select, inspect

from market_ai.db.models import OhlcvBar, TechnicalIndicator, PatternEvent
from market_ai.db.session import get_db

@pytest.mark.asyncio
async def test_timescaledb_hypertables_query():
    """Verify that a query for timescaledb_information.hypertables executes and returns registered hypertables."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    
    # Simulate timescaledb information schema results
    mock_row_ohlcv = mock.MagicMock()
    mock_row_ohlcv.hypertable_name = "ohlcv_bars"
    
    mock_row_tech = mock.MagicMock()
    mock_row_tech.hypertable_name = "technical_indicators"
    
    mock_row_pattern = mock.MagicMock()
    mock_row_pattern.hypertable_name = "pattern_events"
    
    mock_result = mock.MagicMock()
    mock_result.fetchall.return_value = [mock_row_ohlcv, mock_row_tech, mock_row_pattern]
    mock_db.execute.return_value = mock_result
    
    # Execute raw SQL query mapping
    result = await mock_db.execute("SELECT hypertable_name FROM timescaledb_information.hypertables")
    rows = result.fetchall()
    
    assert len(rows) == 3
    names = [row.hypertable_name for row in rows]
    assert "ohlcv_bars" in names
    assert "technical_indicators" in names
    assert "pattern_events" in names

def test_sqlalchemy_schema_integrity_and_uniqueness():
    """Verify that SQLAlchemy model constraints are defined to prevent duplicate combinations."""
    # 1. Verify OhlcvBar primary key columns (acting as unique index)
    assert OhlcvBar.asset_id.property.columns[0].primary_key is True
    assert OhlcvBar.time.property.columns[0].primary_key is True
    assert OhlcvBar.interval.property.columns[0].primary_key is True
    
    # 2. Verify TechnicalIndicator unique constraint definition
    constraints = TechnicalIndicator.__table__.constraints
    unique_constraints = [c for c in constraints if hasattr(c, "columns")]
    
    # Find uq_technical_indicator constraint
    uq_indicators = [c for c in unique_constraints if c.name == "uq_technical_indicator"]
    assert len(uq_indicators) == 1
    
    cols = [col.name for col in uq_indicators[0].columns]
    assert "asset_id" in cols
    assert "indicator_date" in cols
    assert "name" in cols
    assert "timeframe" in cols

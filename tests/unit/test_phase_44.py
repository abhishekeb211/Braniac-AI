import pytest
import os
import pandas as pd
from market_ai.data.training_store import TrainingDataStore

@pytest.fixture
def temp_training_db(tmp_path):
    # Create database inside tmp_path for isolation
    db_file = tmp_path / "test_training.db"
    return str(db_file)

def test_training_store_caching(temp_training_db):
    store = TrainingDataStore(db_path=temp_training_db)
    
    # 1. Verify fallback generation
    rows = store.sync_from_api("AAPL", "1d", days=10)
    assert rows > 0
    
    # 2. Verify loading cached data
    df = store.load_cached_data("AAPL", "1d")
    assert not df.empty
    assert len(df) == rows
    assert "open" in df.columns
    assert "close" in df.columns
    
    # 3. Verify ON CONFLICT updates existing records instead of throwing errors
    double_rows = store.save_data("AAPL", "1d", df)
    assert double_rows == len(df) # Confirms it processed them as updates or ignored

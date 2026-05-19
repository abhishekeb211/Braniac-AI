#!/usr/bin/env python3
"""
Seed script — inserts all known assets from symbol_registry.py into the DB.

Idempotent: uses INSERT ... ON CONFLICT DO NOTHING.

Usage:
    python scripts/seed_assets.py [--dry-run]
    # or inside Docker:
    docker compose exec api python scripts/seed_assets.py
"""

import argparse
import os
import sys

# Ensure project root is on PYTHONPATH
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from config.settings import get_settings
from market_ai.data.assets.symbol_registry import ALL_ASSETS
from market_ai.db.base import Base  # noqa: F401  — ensures models are registered
from market_ai.db.models import Asset


def seed(database_url: str, dry_run: bool = False) -> None:
    """
    Insert all registry assets into the DB.

    Parameters
    ----------
    database_url : sync (psycopg2) URL — use settings.database_url_sync
    dry_run      : if True, print what would be inserted without touching the DB
    """
    # ALL_ASSETS is a list[AssetRecord] (TypedDict) — use dict-key access, not attr access
    rows = [
        {
            "internal_symbol": a["internal_symbol"],
            "display_symbol":  a.get("display_symbol", a["internal_symbol"]),
            "asset_type":      a["asset_type"],
            "yahoo_symbol":    a.get("yahoo_symbol"),
            "ccxt_symbol":     a.get("ccxt_symbol"),
            "isin":            a.get("isin"),
            "lot_size":        a.get("lot_size"),
            "tick_size":       a.get("tick_size"),
            "expiry":          a.get("expiry"),
            "strike_price":    a.get("strike_price"),
            "option_type":     a.get("option_type"),
            "sector":          a.get("sector"),
            "index_membership": a.get("index_membership"),
            "trading_status":  a.get("trading_status", "active"),
            "currency":        a.get("currency", "USD"),
            "exchange":        a.get("exchange"),
            "active":          True,
        }
        for a in ALL_ASSETS
    ]

    if dry_run:
        print(f"[DRY RUN] Would seed {len(rows)} assets:")
        for r in rows:
            print(f"  {r['internal_symbol']:<30}  {r['asset_type']:<15}  {r.get('exchange', '')}")
        return

    engine = create_engine(database_url, echo=False)
    Base.metadata.create_all(engine)  # safe no-op when Alembic already ran

    with Session(engine) as session:
        stmt = pg_insert(Asset).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=["internal_symbol"])
        session.execute(stmt)
        session.commit()

    print(f"Seeded {len(rows)} assets (skipped any duplicates).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed asset registry into the DB.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print assets that would be inserted without writing to the DB",
    )
    args = parser.parse_args()

    settings = get_settings()
    seed(settings.database_url_sync, dry_run=args.dry_run)

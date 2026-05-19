from __future__ import annotations

import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from market_ai.automation.scanner import scan_assets

logger = logging.getLogger(__name__)
router = APIRouter()

class ScanRequest(BaseModel):
    min_volume: float

class ScanResponse(BaseModel):
    symbols: list[str]

@router.post("/run", response_model=ScanResponse)
async def run_scan(payload: ScanRequest):
    try:
        symbols = await scan_assets({"min_volume": payload.min_volume})
        return ScanResponse(symbols=symbols)
    except Exception as exc:
        logger.exception("Scan failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Scan failed: {exc}")

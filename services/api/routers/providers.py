"""Provider catalog and capability endpoints for phased source expansion."""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from market_ai.data.sources.provider_catalog import (
    administratively_disabled_tools,
    capability_summary,
    disable_tool,
    enable_tool,
    tool_capabilities,
    tool_catalog,
)
from market_ai.db.models import User
from market_ai.security.auth import require_admin_user

router = APIRouter()
logger = logging.getLogger(__name__)


class CapabilityManageRequest(BaseModel):
    provider: str = Field(..., description="Provider tool name from catalog")
    action: Literal["disable", "enable"] = Field(..., description="Administrative capability action")
    reason: str = Field(default="", description="Optional audit reason")


class CapabilityManageResponse(BaseModel):
    provider: str
    action: str
    administratively_disabled: bool
    effective_enabled: bool
    disabled_providers: list[str]
    summary: dict[str, int]


@router.get("/catalog")
async def providers_catalog():
    tools = [asdict(tool) for tool in tool_catalog()]
    return {"count": len(tools), "tools": tools}


@router.get("/capabilities")
async def providers_capabilities(include_disabled: bool = Query(default=True)):
    capabilities = tool_capabilities()
    if not include_disabled:
        capabilities = [cap for cap in capabilities if bool(cap["enabled"])]
    return {
        "summary": capability_summary(capabilities),
        "providers": capabilities,
    }


@router.post("/capabilities/manage", response_model=CapabilityManageResponse)
async def manage_provider_capability(
    payload: CapabilityManageRequest,
    current_user: User = Depends(require_admin_user),
):
    try:
        if payload.action == "disable":
            disable_tool(payload.provider)
        else:
            enable_tool(payload.provider)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    capabilities = tool_capabilities()
    selected = next((item for item in capabilities if item["name"] == payload.provider), None)
    if selected is None:
        raise HTTPException(status_code=404, detail=f"Unknown provider: {payload.provider}")

    logger.info(
        "provider capability updated by admin=%s provider=%s action=%s reason=%s effective_enabled=%s",
        getattr(current_user, "username", "unknown"),
        payload.provider,
        payload.action,
        payload.reason,
        selected["enabled"],
    )

    return CapabilityManageResponse(
        provider=payload.provider,
        action=payload.action,
        administratively_disabled=bool(selected["administratively_disabled"]),
        effective_enabled=bool(selected["enabled"]),
        disabled_providers=administratively_disabled_tools(),
        summary=capability_summary(capabilities),
    )

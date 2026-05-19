from __future__ import annotations

import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, Security
from pydantic import BaseModel, Field
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.session import get_db
from market_ai.db.models import HumanApproval, AuditLog, User
from market_ai.security.auth import get_current_user, require_admin_user

logger = logging.getLogger(__name__)
router = APIRouter()


class GovernanceRequestCreate(BaseModel):
    item_type: str = Field(..., description="setup_template | setup_promotion | model_promotion | news_source | official_source | signal_rule | risk_threshold | data_vendor | public_release")
    item_identifier: str = Field(..., description="Unique name/identifier of the item under review")
    payload: Optional[Dict[str, Any]] = Field(None, description="Detailed configuration or context of the review request")


class StatusTransition(BaseModel):
    status: str = Field(..., description="draft | tested | reviewed | approved | active | retired")
    comments: Optional[str] = Field(None, description="Optional comments on the review state transition")


@router.post("/requests", status_code=201)
async def create_governance_request(
    payload: GovernanceRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_user),
):
    """
    Creates a new Human-in-the-Loop approval request.
    """
    valid_types = {
        "setup_template", "setup_promotion", "model_promotion",
        "news_source", "official_source", "signal_rule",
        "risk_threshold", "data_vendor", "public_release"
    }
    if payload.item_type not in valid_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid item_type '{payload.item_type}'. Must be one of: {', '.join(valid_types)}"
        )

    req = HumanApproval(
        item_type=payload.item_type,
        item_identifier=payload.item_identifier,
        status="draft",
        requested_by=current_user.username,
        payload=payload.payload
    )
    db.add(req)
    await db.commit()
    await db.refresh(req)

    # Audit logging
    db.add(AuditLog(
        user_id=current_user.id,
        action="create_governance_request",
        entity_type=payload.item_type,
        entity_id=payload.item_identifier,
        payload={"request_id": req.id},
        outcome="success"
    ))
    await db.commit()

    return {
        "status": "success",
        "message": "Governance request created successfully.",
        "request_id": req.id,
        "item_type": req.item_type,
        "item_identifier": req.item_identifier,
        "lifecycle_status": req.status,
    }


@router.get("/requests")
async def list_governance_requests(
    item_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """
    List and filter human approval requests.
    """
    stmt = select(HumanApproval).order_by(desc(HumanApproval.created_at))
    if item_type:
        stmt = stmt.where(HumanApproval.item_type == item_type)
    if status:
        stmt = stmt.where(HumanApproval.status == status)

    result = await db.execute(stmt)
    rows = result.scalars().all()
    return [
        {
            "id": r.id,
            "item_type": r.item_type,
            "item_identifier": r.item_identifier,
            "status": r.status,
            "requested_by": r.requested_by,
            "reviewed_by": r.reviewed_by,
            "payload": r.payload,
            "created_at": r.created_at.isoformat(),
            "updated_at": r.updated_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/requests/{request_id}")
async def get_governance_request(
    request_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Fetch a detailed human-in-the-loop review item.
    """
    result = await db.execute(select(HumanApproval).where(HumanApproval.id == request_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Request ID {request_id} not found.")
    return {
        "id": row.id,
        "item_type": row.item_type,
        "item_identifier": row.item_identifier,
        "status": row.status,
        "requested_by": row.requested_by,
        "reviewed_by": row.reviewed_by,
        "payload": row.payload,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }


@router.put("/requests/{request_id}/status")
async def transition_governance_status(
    request_id: int,
    payload: StatusTransition,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user),
):
    """
    Transitions the lifecycle state of a governance item.
    Flow: draft -> tested -> reviewed -> approved -> active -> retired
    Only admins are authorized to transition status.
    """
    valid_states = ["draft", "tested", "reviewed", "approved", "active", "retired"]
    if payload.status not in valid_states:
        raise HTTPException(status_code=400, detail=f"Invalid target status '{payload.status}'.")

    result = await db.execute(select(HumanApproval).where(HumanApproval.id == request_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Request ID {request_id} not found.")

    old_status = row.status
    row.status = payload.status
    row.reviewed_by = current_user.username
    await db.commit()

    # Log operational audit event
    db.add(AuditLog(
        user_id=current_user.id,
        action="transition_governance_state",
        entity_type=row.item_type,
        entity_id=row.item_identifier,
        payload={
            "request_id": row.id,
            "old_status": old_status,
            "new_status": payload.status,
            "comments": payload.comments
        },
        outcome="success"
    ))
    await db.commit()

    return {
        "id": row.id,
        "item_type": row.item_type,
        "item_identifier": row.item_identifier,
        "previous_status": old_status,
        "current_status": row.status,
        "reviewed_by": row.reviewed_by,
        "comments": payload.comments
    }

"""Change plan endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel
from typing import Optional

from backend.config import get_settings
from backend.services.change_plan import ChangePlanBuilder

router = APIRouter(prefix="/change-plans", tags=["change_plans"])


class CreatePlanRequest(BaseModel):
    title: str
    description: str = ""
    operations: list[dict]
    snapshot: dict = {}
    triggered_by: str = "api"


class ApplyPlanRequest(BaseModel):
    confirmation: str  # Must be "APPLY"


@router.post("/")
def create_plan(
    req: CreatePlanRequest,
    customer_id: str | None = Query(default=None),
    settings=Depends(get_settings),
):
    """Create a new change plan (does NOT apply anything)."""
    cid = customer_id or settings.google_ads_customer_id
    builder = ChangePlanBuilder(customer_id=cid, settings=settings)
    result = builder.build(
        title=req.title,
        description=req.description,
        operations=req.operations,
        snapshot=req.snapshot,
        triggered_by=req.triggered_by,
    )
    return result.to_dict()


@router.get("/")
def list_plans(
    customer_id: str | None = Query(default=None),
    settings=Depends(get_settings),
):
    """List pending change plans."""
    cid = customer_id or settings.google_ads_customer_id
    builder = ChangePlanBuilder(customer_id=cid, settings=settings)
    plans = builder.get_pending_plans()
    return [
        {
            "plan_id": p.plan_id,
            "title": p.title,
            "status": p.status,
            "risk_level": p.risk_level,
            "created_at": p.created_at.isoformat(),
        }
        for p in plans
    ]


@router.post("/{plan_id}/apply")
def apply_plan(
    plan_id: str,
    req: ApplyPlanRequest,
    customer_id: str | None = Query(default=None),
    settings=Depends(get_settings),
):
    """
    Apply a change plan. Requires confirmation='APPLY' in request body.
    This is the only code path that triggers mutations.
    """
    cid = customer_id or settings.google_ads_customer_id
    builder = ChangePlanBuilder(customer_id=cid, settings=settings)
    try:
        result = builder.apply(plan_id, req.confirmation)
        return result.to_dict()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{plan_id}/rollback")
def rollback_guidance(
    plan_id: str,
    customer_id: str | None = Query(default=None),
    settings=Depends(get_settings),
):
    """Get rollback guidance for a previously applied plan."""
    cid = customer_id or settings.google_ads_customer_id
    builder = ChangePlanBuilder(customer_id=cid, settings=settings)
    return {"rollback_guide": builder.rollback(plan_id)}

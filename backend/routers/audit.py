"""Audit endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from backend.database import get_session
from backend.services.audit import AuditEngine
from backend.config import get_settings

router = APIRouter(prefix="/audit", tags=["audit"])


@router.post("/run")
def run_audit(
    customer_id: str | None = Query(default=None),
    settings=Depends(get_settings),
):
    """Run a full account audit and return scored findings."""
    cid = customer_id or settings.google_ads_customer_id
    engine = AuditEngine(customer_id=cid, settings=settings)
    result = engine.run()
    return result.to_dict()


@router.get("/history")
def audit_history(
    customer_id: str | None = Query(default=None),
    limit: int = Query(default=10),
    session: Session = Depends(get_session),
    settings=Depends(get_settings),
):
    """Return past audit snapshots for trend analysis."""
    from sqlmodel import select
    from backend.models.change_plan import AuditSnapshot

    cid = customer_id or settings.google_ads_customer_id
    snaps = session.exec(
        select(AuditSnapshot)
        .where(AuditSnapshot.customer_id == cid)
        .order_by(AuditSnapshot.created_at.desc())  # type: ignore
        .limit(limit)
    ).all()
    return [
        {
            "date": s.snapshot_date,
            "score": s.audit_score,
            "top_findings": s.findings_json,
        }
        for s in snaps
    ]

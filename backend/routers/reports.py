"""Reporting endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.config import get_settings
from backend.services.reporting import ReportingService

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/weekly")
def weekly_report(
    customer_id: str | None = Query(default=None),
    date_range: str = Query(default="LAST_7_DAYS"),
    settings=Depends(get_settings),
):
    """Generate weekly performance report."""
    cid = customer_id or settings.google_ads_customer_id
    service = ReportingService(customer_id=cid, settings=settings)
    report = service.generate_weekly_report(date_range=date_range)
    return report.to_dict()

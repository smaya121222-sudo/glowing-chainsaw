"""Data ingestion endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.config import get_settings
from backend.services.ingestion import IngestionService

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/full")
def full_ingestion(
    customer_id: str | None = Query(default=None),
    settings=Depends(get_settings),
):
    """Pull all data from Google Ads and cache in SQLite."""
    cid = customer_id or settings.google_ads_customer_id
    service = IngestionService(customer_id=cid, settings=settings)
    counts = service.run_full_ingestion()
    return {"status": "ok", "ingested": counts}


@router.post("/snapshot")
def take_snapshot(
    customer_id: str | None = Query(default=None),
    settings=Depends(get_settings),
):
    """Take a daily performance snapshot."""
    cid = customer_id or settings.google_ads_customer_id
    service = IngestionService(customer_id=cid, settings=settings)
    service.take_daily_snapshot()
    return {"status": "ok", "message": "Daily snapshot taken."}

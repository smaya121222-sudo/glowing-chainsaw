"""Negative keyword endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.config import get_settings
from backend.services.negative_keywords import NegativeKeywordEngine

router = APIRouter(prefix="/negatives", tags=["negatives"])


@router.get("/suggestions")
def get_suggestions(
    customer_id: str | None = Query(default=None),
    categories: str | None = Query(default=None, description="Comma-separated category filter"),
    settings=Depends(get_settings),
):
    """Return negative keyword suggestions with blocked-query previews."""
    cid = customer_id or settings.google_ads_customer_id
    engine = NegativeKeywordEngine(customer_id=cid)
    cat_filter = [c.strip() for c in categories.split(",")] if categories else None
    suggestions = engine.generate_suggestions(categories=cat_filter)
    return {
        "count": len(suggestions),
        "suggestions": engine.format_for_display(suggestions),
    }


@router.get("/categories")
def get_categories():
    """Return available negative keyword categories."""
    engine = NegativeKeywordEngine()
    return {"categories": engine.get_categories()}

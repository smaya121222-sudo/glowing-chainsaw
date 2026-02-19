"""
Google Ads Copilot — FastAPI Application
Angels Truck Care | Crestwood, IL
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import get_settings
from backend.database import init_db
from backend.routers import audit, negatives, generate, change_plans, ingest, reports

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB on startup."""
    logger.info("Starting Google Ads Copilot...")
    init_db()
    settings = get_settings()
    logger.info("Business: %s | Customer ID: %s", settings.business_name, settings.google_ads_customer_id)
    logger.info("LLM mode: %s", "enabled" if settings.has_llm else "rules-only")
    logger.info("Google Ads: %s", "connected" if settings.has_google_ads else "offline/mock")
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title="Google Ads Copilot — Angels Truck Care",
    description=(
        "Local-first Google Ads optimization bot for Angels Truck Care. "
        "Analyze → Recommend → Generate Change Plan → Wait for APPLY."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ──────────────────────────────────────────────────────────────────
app.include_router(audit.router)
app.include_router(negatives.router)
app.include_router(generate.router)
app.include_router(change_plans.router)
app.include_router(ingest.router)
app.include_router(reports.router)


@app.get("/", tags=["root"])
def root():
    settings = get_settings()
    return {
        "name": "Google Ads Copilot",
        "business": settings.business_name,
        "customer_id": settings.google_ads_customer_id,
        "mode": {
            "google_ads": "live" if settings.has_google_ads else "offline",
            "llm": "enabled" if settings.has_llm else "rules_only",
        },
        "docs": "/docs",
        "endpoints": {
            "audit": "POST /audit/run",
            "negatives": "GET /negatives/suggestions",
            "rsas": "GET /generate/rsas",
            "assets": "GET /generate/assets",
            "change_plans": "POST /change-plans/",
            "apply": "POST /change-plans/{plan_id}/apply",
            "report": "GET /reports/weekly",
            "ingest": "POST /ingest/full",
        },
        "safety": "No changes applied without explicit APPLY confirmation.",
    }


@app.get("/health", tags=["root"])
def health():
    return {"status": "ok"}

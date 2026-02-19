"""Asset / extension models."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class Asset(SQLModel, table=True):
    __tablename__ = "assets"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    asset_id: str = Field(index=True)
    asset_type: str  # CALL, CALLOUT, SITELINK, STRUCTURED_SNIPPET, LOCATION
    # Common
    name: str = ""
    status: str = "ENABLED"
    # Call
    phone_number: Optional[str] = None
    call_conversion_reporting_state: Optional[str] = None
    # Callout
    callout_text: Optional[str] = None
    # Sitelink
    sitelink_text: Optional[str] = None
    sitelink_description1: Optional[str] = None
    sitelink_description2: Optional[str] = None
    sitelink_final_url: Optional[str] = None
    # Structured snippet
    snippet_header: Optional[str] = None
    snippet_values: Optional[str] = None  # JSON list
    # Location
    location_name: Optional[str] = None
    # Policy
    policy_summary: str = ""
    disapproval_reasons: str = "[]"
    # Campaign/adgroup linkage (serialized JSON)
    linked_campaigns: str = "[]"
    linked_ad_groups: str = "[]"
    fetched_at: datetime = Field(default_factory=datetime.utcnow)

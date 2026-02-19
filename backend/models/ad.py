"""Ad (RSA) models."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class Ad(SQLModel, table=True):
    __tablename__ = "ads"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    campaign_id: str = Field(index=True)
    ad_group_id: str = Field(index=True)
    ad_id: str = Field(index=True)
    ad_type: str = "RESPONSIVE_SEARCH_AD"
    status: str = "ENABLED"
    # Serialized JSON
    headlines_json: str = "[]"      # list of {text, pinned_field}
    descriptions_json: str = "[]"   # list of {text, pinned_field}
    final_urls: str = "[]"
    policy_summary: str = ""        # APPROVED / DISAPPROVED / etc.
    disapproval_reasons: str = "[]"
    strength: str = ""              # EXCELLENT / GOOD / POOR
    impressions: int = 0
    clicks: int = 0
    ctr: float = 0.0
    conversions: float = 0.0
    cost_micros: int = 0
    fetched_at: datetime = Field(default_factory=datetime.utcnow)

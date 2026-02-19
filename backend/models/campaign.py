"""Campaign and AdGroup models."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class Campaign(SQLModel, table=True):
    __tablename__ = "campaigns"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    campaign_id: str = Field(index=True)
    name: str
    status: str = "ENABLED"
    bidding_strategy_type: str = ""
    target_cpa_micros: Optional[int] = None
    target_roas: Optional[float] = None
    budget_micros: Optional[int] = None
    budget_id: Optional[str] = None
    advertising_channel_type: str = ""
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    # Serialized JSON strings
    location_ids: str = "[]"       # JSON list of location criterion IDs
    ad_schedule_json: str = "[]"   # JSON list of schedule entries
    device_adjustments: str = "{}" # JSON map
    fetched_at: datetime = Field(default_factory=datetime.utcnow)


class AdGroup(SQLModel, table=True):
    __tablename__ = "ad_groups"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    campaign_id: str = Field(index=True)
    ad_group_id: str = Field(index=True)
    name: str
    status: str = "ENABLED"
    cpc_bid_micros: Optional[int] = None
    type: str = "SEARCH_STANDARD"
    fetched_at: datetime = Field(default_factory=datetime.utcnow)

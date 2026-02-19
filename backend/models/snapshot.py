"""Daily data snapshots for trend comparison."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class DailySnapshot(SQLModel, table=True):
    __tablename__ = "daily_snapshots"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    snapshot_date: str  # YYYY-MM-DD
    entity_type: str    # campaign | ad_group | keyword | account
    entity_id: str
    data_json: str = "{}"  # full serialized entity state
    metrics_json: str = "{}"  # cost, clicks, impressions, conversions
    created_at: datetime = Field(default_factory=datetime.utcnow)

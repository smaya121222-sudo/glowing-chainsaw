"""Conversion tracking models."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class ConversionAction(SQLModel, table=True):
    __tablename__ = "conversion_actions"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    conversion_action_id: str = Field(index=True)
    name: str
    status: str = "ENABLED"
    type: str = ""   # PHONE_CALL, WEBPAGE, etc.
    category: str = ""  # PHONE_CALL_LEAD, etc.
    counting_type: str = ""
    include_in_conversions_metric: bool = True
    value_settings_default_value: float = 0.0
    primary_for_goal: bool = False
    fetched_at: datetime = Field(default_factory=datetime.utcnow)


class ConversionMetric(SQLModel, table=True):
    __tablename__ = "conversion_metrics"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    campaign_id: str = Field(index=True)
    date: str  # YYYY-MM-DD
    conversions: float = 0.0
    conversion_value: float = 0.0
    cost_micros: int = 0
    clicks: int = 0
    impressions: int = 0
    phone_calls: float = 0.0
    fetched_at: datetime = Field(default_factory=datetime.utcnow)

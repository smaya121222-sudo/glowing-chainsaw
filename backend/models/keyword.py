"""Keyword and negative keyword models."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class Keyword(SQLModel, table=True):
    __tablename__ = "keywords"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    campaign_id: str = Field(index=True)
    ad_group_id: str = Field(index=True)
    criterion_id: str = Field(index=True)
    text: str
    match_type: str  # EXACT, PHRASE, BROAD
    status: str = "ENABLED"
    cpc_bid_micros: Optional[int] = None
    quality_score: Optional[int] = None
    fetched_at: datetime = Field(default_factory=datetime.utcnow)


class NegativeKeyword(SQLModel, table=True):
    __tablename__ = "negative_keywords"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    campaign_id: Optional[str] = None  # None = account-level list
    ad_group_id: Optional[str] = None
    list_name: Optional[str] = None
    text: str
    match_type: str  # EXACT, PHRASE, BROAD
    category: str = ""  # diy, job_seeker, parts, light_duty, wrong_trailer, rental
    fetched_at: datetime = Field(default_factory=datetime.utcnow)


class SearchTerm(SQLModel, table=True):
    __tablename__ = "search_terms"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    campaign_id: str
    ad_group_id: str
    search_term: str
    match_type: str = ""
    impressions: int = 0
    clicks: int = 0
    cost_micros: int = 0
    conversions: float = 0.0
    date_range: str = "LAST_30_DAYS"
    fetched_at: datetime = Field(default_factory=datetime.utcnow)

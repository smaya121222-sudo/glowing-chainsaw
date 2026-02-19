"""Change plan models — core safety layer."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class ChangePlan(SQLModel, table=True):
    __tablename__ = "change_plans"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    plan_id: str = Field(index=True, unique=True)
    title: str
    description: str = ""
    status: str = "PENDING"  # PENDING | APPLIED | REJECTED | ROLLED_BACK
    # Human-readable summary (markdown)
    human_summary: str = ""
    # Machine-readable mutate operations JSON
    operations_json: str = "[]"
    # Pre-change snapshot JSON
    snapshot_json: str = "{}"
    # Validation results JSON
    validation_json: str = "{}"
    risk_level: str = "LOW"  # LOW | MEDIUM | HIGH
    # Who triggered
    triggered_by: str = "system"
    applied_at: Optional[datetime] = None
    rolled_back_at: Optional[datetime] = None
    # Google Ads change history link
    change_history_url: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class AuditSnapshot(SQLModel, table=True):
    """Daily audit result stored for trending."""
    __tablename__ = "audit_snapshots"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True)
    snapshot_date: str  # YYYY-MM-DD
    audit_score: float  # 0-100
    findings_json: str = "[]"
    summary_json: str = "{}"
    created_at: datetime = Field(default_factory=datetime.utcnow)

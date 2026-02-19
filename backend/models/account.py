"""Account and credential models."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class Account(SQLModel, table=True):
    __tablename__ = "accounts"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: str = Field(index=True, unique=True)
    descriptive_name: str = ""
    currency_code: str = "USD"
    time_zone: str = "America/Chicago"
    status: str = "ENABLED"
    is_mcc: bool = False
    login_customer_id: Optional[str] = None
    fetched_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class EncryptedCredential(SQLModel, table=True):
    """Stores OAuth tokens + API keys encrypted at rest."""
    __tablename__ = "encrypted_credentials"

    id: Optional[int] = Field(default=None, primary_key=True)
    key_name: str = Field(index=True, unique=True)
    encrypted_value: bytes
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

"""Central configuration using pydantic-settings."""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Google Ads ─────────────────────────────────────────────────────────
    google_ads_developer_token: str = ""
    google_ads_client_id: str = ""
    google_ads_client_secret: str = ""
    google_ads_refresh_token: str = ""
    google_ads_customer_id: str = ""
    google_ads_login_customer_id: str = ""

    # ── LLM ────────────────────────────────────────────────────────────────
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-haiku-20241022"

    # ── Encryption ─────────────────────────────────────────────────────────
    encryption_key: str = ""

    # ── Database ───────────────────────────────────────────────────────────
    database_url: str = "sqlite:///./data/copilot.db"

    # ── FastAPI ────────────────────────────────────────────────────────────
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_secret_key: str = "change-me-in-production"

    # ── Business ───────────────────────────────────────────────────────────
    business_name: str = "Angels Truck Care"
    business_address: str = "4510 W 137th St, Crestwood, IL 60445"
    business_phone: str = "(773) 675-7367"
    business_hours_start: int = 7   # 7 AM
    business_hours_end: int = 18    # 6 PM
    business_timezone: str = "America/Chicago"
    business_days: str = "MONDAY,TUESDAY,WEDNESDAY,THURSDAY,FRIDAY"

    # ── Alerts ─────────────────────────────────────────────────────────────
    spend_spike_threshold_pct: float = 50.0
    calls_drop_threshold_pct: float = 30.0
    alert_check_interval_hours: int = 6

    # ── Safety ─────────────────────────────────────────────────────────────
    max_budget_increase_pct: float = 20.0
    require_explicit_apply: bool = True

    # ── Derived helpers ────────────────────────────────────────────────────
    @property
    def has_google_ads(self) -> bool:
        return bool(
            self.google_ads_developer_token
            and self.google_ads_client_id
            and self.google_ads_client_secret
            and self.google_ads_refresh_token
            and self.google_ads_customer_id
        )

    @property
    def has_llm(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def clean_customer_id(self) -> str:
        """Return customer ID without dashes."""
        return self.google_ads_customer_id.replace("-", "")

    @property
    def business_day_list(self) -> list[str]:
        return [d.strip() for d in self.business_days.split(",") if d.strip()]


# ── Service metadata ────────────────────────────────────────────────────────
OFFERED_SERVICES: list[str] = [
    "Preventative Truck Maintenance",
    "Electrical Repairs",
    "Engine Service",
    "Transmission Service",
    "Paint & Body Work",
    "AC Service",
    "Alignment",
    "Software Diagnostics",
    "Advanced OEM Computer Diagnostics",
    "Truck Customization",
    "Tires",
]

# ── Forbidden claim fragments (policy risk scanner) ─────────────────────────
FORBIDDEN_CLAIMS: list[str] = [
    "24/7",
    "24-7",
    "same-day",
    "same day",
    "mobile service",
    "roadside",
    "best price",
    "cheapest",
    "#1",
    "number one",
    "guaranteed",
    "certified",
    "fastest",
]

# ── RSA character limits ────────────────────────────────────────────────────
RSA_HEADLINE_MAX = 30
RSA_DESCRIPTION_MAX = 90
RSA_HEADLINE_COUNT_MAX = 15
RSA_DESCRIPTION_COUNT_MAX = 4

# ── Asset limits ────────────────────────────────────────────────────────────
CALLOUT_MAX_CHARS = 25
SITELINK_HEADLINE_MAX = 25
SITELINK_DESCRIPTION_MAX = 35
SNIPPET_MAX_CHARS = 25


@lru_cache
def get_settings() -> Settings:
    return Settings()
